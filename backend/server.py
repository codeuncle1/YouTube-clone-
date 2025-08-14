from fastapi import FastAPI, APIRouter, HTTPException, UploadFile, File, Form, Header, Cookie, Response, Depends
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid
from datetime import datetime, timedelta
import aiofiles
import requests
import json
import mimetypes
import subprocess
import shutil

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create uploads directory
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

# Create the main app without a prefix
app = FastAPI()

# Mount static files for video streaming
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Models
class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: str
    name: str
    picture: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

class Session(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    session_token: str
    expires_at: datetime
    created_at: datetime = Field(default_factory=datetime.utcnow)

class Video(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str = ""
    filename: str
    file_path: str
    file_size: int
    duration: Optional[float] = None
    thumbnail_path: Optional[str] = None
    uploader_id: str
    uploader_name: str
    views: int = 0
    likes: int = 0
    dislikes: int = 0
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class Comment(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    video_id: str
    user_id: str
    user_name: str
    content: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

class VideoResponse(BaseModel):
    id: str
    title: str
    description: str
    filename: str
    file_size: int
    duration: Optional[float]
    thumbnail_path: Optional[str]
    uploader_id: str
    uploader_name: str
    views: int
    likes: int
    dislikes: int
    created_at: datetime
    updated_at: datetime

# Auth helper functions
async def get_current_user(session_token: Optional[str] = Cookie(None), authorization: Optional[str] = Header(None)):
    if not session_token and authorization:
        if authorization.startswith("Bearer "):
            session_token = authorization[7:]
    
    if not session_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    session = await db.sessions.find_one({"session_token": session_token})
    if not session or session["expires_at"] < datetime.utcnow():
        raise HTTPException(status_code=401, detail="Session expired")
    
    user = await db.users.find_one({"id": session["user_id"]})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    
    return user

# Video helper functions
def get_video_duration(file_path: str) -> Optional[float]:
    try:
        result = subprocess.run([
            'ffprobe', '-v', 'quiet', '-show_entries', 'format=duration',
            '-of', 'csv=p=0', file_path
        ], capture_output=True, text=True)
        return float(result.stdout.strip()) if result.stdout.strip() else None
    except:
        return None

def generate_thumbnail(video_path: str, thumbnail_path: str):
    try:
        subprocess.run([
            'ffmpeg', '-i', video_path, '-ss', '00:00:01.000',
            '-vframes', '1', '-y', thumbnail_path
        ], capture_output=True)
    except:
        pass

# Authentication endpoints
@api_router.post("/auth/session")
async def create_session(response: Response, session_id: str = Header(..., alias="x-session-id")):
    # Call Emergent Auth API
    headers = {"X-Session-ID": session_id}
    auth_response = requests.get("https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data", headers=headers)
    
    if auth_response.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid session")
    
    auth_data = auth_response.json()
    
    # Check if user exists, if not create new user
    existing_user = await db.users.find_one({"email": auth_data["email"]})
    if not existing_user:
        user = User(
            email=auth_data["email"],
            name=auth_data["name"],
            picture=auth_data["picture"]
        )
        await db.users.insert_one(user.dict())
        user_id = user.id
    else:
        user_id = existing_user["id"]
    
    # Create session
    session_token = auth_data["session_token"]
    expires_at = datetime.utcnow() + timedelta(days=7)
    
    session = Session(
        user_id=user_id,
        session_token=session_token,
        expires_at=expires_at
    )
    
    await db.sessions.insert_one(session.dict())
    
    # Set cookie (expires_at is already UTC)
    response.set_cookie(
        key="session_token",
        value=session_token,
        expires=expires_at.replace(tzinfo=None),  # Remove timezone info for cookie
        path="/",
        httponly=True,
        secure=True,
        samesite="none"
    )
    
    return {"message": "Session created successfully", "user_id": user_id}

@api_router.get("/auth/me")
async def get_current_user_info(current_user = Depends(get_current_user)):
    return current_user

@api_router.post("/auth/logout")
async def logout(response: Response, session_token: Optional[str] = Cookie(None)):
    if session_token:
        await db.sessions.delete_one({"session_token": session_token})
        response.delete_cookie("session_token", path="/")
    
    return {"message": "Logged out successfully"}

# Video endpoints
@api_router.post("/videos/upload")
async def upload_video(
    title: str = Form(...),
    description: str = Form(""),
    file: UploadFile = File(...),
    current_user = Depends(get_current_user)
):
    if not file.content_type.startswith('video/'):
        raise HTTPException(status_code=400, detail="File must be a video")
    
    # Generate unique filename
    file_extension = os.path.splitext(file.filename)[1]
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = UPLOAD_DIR / unique_filename
    
    # Save file
    async with aiofiles.open(file_path, 'wb') as f:
        content = await file.read()
        await f.write(content)
    
    file_size = len(content)
    
    # Get video duration
    duration = get_video_duration(str(file_path))
    
    # Generate thumbnail
    thumbnail_filename = f"{uuid.uuid4()}.jpg"
    thumbnail_path = UPLOAD_DIR / thumbnail_filename
    generate_thumbnail(str(file_path), str(thumbnail_path))
    
    # Create video record
    video = Video(
        title=title,
        description=description,
        filename=unique_filename,
        file_path=str(file_path),
        file_size=file_size,
        duration=duration,
        thumbnail_path=thumbnail_filename if thumbnail_path.exists() else None,
        uploader_id=current_user["id"],
        uploader_name=current_user["name"]
    )
    
    await db.videos.insert_one(video.dict())
    
    return {"message": "Video uploaded successfully", "video_id": video.id}

@api_router.get("/videos", response_model=List[VideoResponse])
async def get_videos(skip: int = 0, limit: int = 20):
    videos = await db.videos.find().skip(skip).limit(limit).sort("created_at", -1).to_list(limit)
    return [VideoResponse(**video) for video in videos]

@api_router.get("/videos/{video_id}", response_model=VideoResponse)
async def get_video(video_id: str):
    video = await db.videos.find_one({"id": video_id})
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Increment view count
    await db.videos.update_one({"id": video_id}, {"$inc": {"views": 1}})
    video["views"] += 1
    
    return VideoResponse(**video)

@api_router.get("/videos/{video_id}/stream")
async def stream_video(video_id: str):
    video = await db.videos.find_one({"id": video_id})
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    file_path = Path(video["file_path"])
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Video file not found")
    
    return FileResponse(file_path, media_type="video/mp4")

@api_router.get("/videos/{video_id}/thumbnail")
async def get_thumbnail(video_id: str):
    video = await db.videos.find_one({"id": video_id})
    if not video or not video.get("thumbnail_path"):
        raise HTTPException(status_code=404, detail="Thumbnail not found")
    
    thumbnail_path = UPLOAD_DIR / video["thumbnail_path"]
    if not thumbnail_path.exists():
        raise HTTPException(status_code=404, detail="Thumbnail file not found")
    
    return FileResponse(thumbnail_path, media_type="image/jpeg")

@api_router.get("/videos/user/{user_id}", response_model=List[VideoResponse])
async def get_user_videos(user_id: str, skip: int = 0, limit: int = 20):
    videos = await db.videos.find({"uploader_id": user_id}).skip(skip).limit(limit).sort("created_at", -1).to_list(limit)
    return [VideoResponse(**video) for video in videos]

@api_router.post("/videos/{video_id}/like")
async def like_video(video_id: str, current_user = Depends(get_current_user)):
    video = await db.videos.find_one({"id": video_id})
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    await db.videos.update_one({"id": video_id}, {"$inc": {"likes": 1}})
    return {"message": "Video liked"}

@api_router.post("/videos/{video_id}/dislike")
async def dislike_video(video_id: str, current_user = Depends(get_current_user)):
    video = await db.videos.find_one({"id": video_id})
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    await db.videos.update_one({"id": video_id}, {"$inc": {"dislikes": 1}})
    return {"message": "Video disliked"}

# Comments endpoints
@api_router.post("/videos/{video_id}/comments")
async def add_comment(video_id: str, content: str = Form(...), current_user = Depends(get_current_user)):
    video = await db.videos.find_one({"id": video_id})
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    
    comment = Comment(
        video_id=video_id,
        user_id=current_user["id"],
        user_name=current_user["name"],
        content=content
    )
    
    await db.comments.insert_one(comment.dict())
    return {"message": "Comment added", "comment_id": comment.id}

@api_router.get("/videos/{video_id}/comments")
async def get_comments(video_id: str, skip: int = 0, limit: int = 50):
    comments = await db.comments.find({"video_id": video_id}).skip(skip).limit(limit).sort("created_at", -1).to_list(limit)
    return comments

# Search endpoint
@api_router.get("/videos/search/{query}", response_model=List[VideoResponse])
async def search_videos(query: str, skip: int = 0, limit: int = 20):
    videos = await db.videos.find({
        "$or": [
            {"title": {"$regex": query, "$options": "i"}},
            {"description": {"$regex": query, "$options": "i"}}
        ]
    }).skip(skip).limit(limit).to_list(limit)
    return [VideoResponse(**video) for video in videos]

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()