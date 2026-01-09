import os
import json
import uuid
import io
from typing import List
from fastapi import FastAPI, Request, HTTPException, Depends, BackgroundTasks, UploadFile, File
from fastapi.responses import RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
import requests
import face_recognition
import numpy as np
import chromadb
from chromadb.config import Settings
from dotenv import load_dotenv
from PIL import Image

# Load environment variables
load_dotenv()

app = FastAPI(title="SnapShare AI Backend")

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Add session middleware for storing OAuth tokens
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SESSION_SECRET_KEY", "your-very-secret-key"))

# Initialize ChromaDB (Local Storage)
chroma_client = chromadb.PersistentClient(path="./chroma_db")
collection = chroma_client.get_or_create_collection(name="photo_faces")

# Google Photos API Scopes
SCOPES = ['https://www.googleapis.com/auth/photoslibrary.readonly']

# OAuth2 Configuration
CLIENT_CONFIG = {
    "web": {
        "client_id": os.getenv("GOOGLE_CLIENT_ID"),
        "project_id": os.getenv("GOOGLE_PROJECT_ID"),
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
        "client_secret": os.getenv("GOOGLE_CLIENT_SECRET"),
        "redirect_uris": [os.getenv("GOOGLE_CALLBACK_URL")]
    }
}

def get_credentials(request: Request):
    token = request.session.get('google_token')
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    return Credentials(
        token=token['token'],
        refresh_token=token.get('refresh_token'),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.getenv("GOOGLE_CLIENT_ID"),
        client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
        scopes=SCOPES
    )

async def process_album_faces(album_id: str, creds_token: str):
    """Background task to fetch photos, generate embeddings, and store in ChromaDB."""
    headers = {'Authorization': f'Bearer {creds_token}'}
    
    # 1. Fetch photos from album
    payload = {"albumId": album_id, "pageSize": 100}
    response = requests.post(
        'https://photoslibrary.googleapis.com/v1/mediaItems:search',
        headers=headers,
        json=payload
    )
    
    if response.status_code != 200:
        print(f"Error fetching photos: {response.text}")
        return

    media_items = response.json().get('mediaItems', [])
    
    for item in media_items:
        if not item.get('mimeType', '').startswith('image/'):
            continue
            
        base_url = item.get('baseUrl')
        # Use a slightly larger thumbnail for recognition accuracy
        img_url = f"{base_url}=w1024" 
        
        try:
            # 2. Download and process image
            img_response = requests.get(img_url)
            img = Image.open(io.BytesIO(img_response.content)).convert('RGB')
            img_array = np.array(img)
            
            # 3. Detect and Encode faces
            face_locations = face_recognition.face_locations(img_array)
            face_encodings = face_recognition.face_encodings(img_array, face_locations)
            
            if face_encodings:
                # 4. Store in ChromaDB
                ids = [str(uuid.uuid4()) for _ in face_encodings]
                # Convert numpy arrays to list for ChromaDB
                embeddings = [enc.tolist() for enc in face_encodings]
                metadatas = [{
                    "photo_id": item.get('id'),
                    "filename": item.get('filename'),
                    "base_url": base_url,
                    "thumbnail_url": f"{base_url}=w500"
                } for _ in face_encodings]
                
                collection.add(
                    ids=ids,
                    embeddings=embeddings,
                    metadatas=metadatas
                )
                print(f"Processed {len(face_encodings)} faces in {item.get('filename')}")
            else:
                print(f"No faces found in {item.get('filename')}")
                
        except Exception as e:
            print(f"Failed to process {item.get('filename')}: {str(e)}")

@app.get("/")
async def read_index():
    return FileResponse('static/index.html')

@app.post("/search")
async def search_by_face(file: UploadFile = File(...)):
    """Search for photos containing the face in the uploaded selfie."""
    try:
        # Read the uploaded selfie
        contents = await file.read()
        img = Image.open(io.BytesIO(contents)).convert('RGB')
        img_array = np.array(img)
        
        # Encode faces in the selfie
        face_locations = face_recognition.face_locations(img_array)
        face_encodings = face_recognition.face_encodings(img_array, face_locations)
        
        if not face_encodings:
            raise HTTPException(status_code=400, detail="No face detected in selfie.")
            
        # Use the first face found in the selfie
        query_embedding = face_encodings[0].tolist()
        
        # Search ChromaDB
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=20,
            include=['metadatas', 'distances']
        )
        
        # Process results
        matches = []
        seen_photos = set()
        
        if results['ids'] and len(results['ids'][0]) > 0:
            for i in range(len(results['ids'][0])):
                metadata = results['metadatas'][0][i]
                distance = results['distances'][0][i]
                
                # Distance < 0.6 is generally a good match
                if distance < 0.6 and metadata['photo_id'] not in seen_photos:
                    matches.append({
                        "photo_id": metadata['photo_id'],
                        "filename": metadata['filename'],
                        "thumbnail_url": metadata['thumbnail_url'],
                        "direct_url": metadata['base_url'],
                        "confidence": float(1 - distance)
                    })
                    seen_photos.add(metadata['photo_id'])
                
        return {"matches": matches}
        
    except Exception as e:
        print(f"Search error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/auth/login")
async def login(request: Request):
    flow = Flow.from_client_config(
        CLIENT_CONFIG,
        scopes=SCOPES,
        redirect_uri=os.getenv("GOOGLE_CALLBACK_URL")
    )
    authorization_url, state = flow.authorization_url(
        access_type='offline',
        include_granted_scopes='true'
    )
    request.session['state'] = state
    return RedirectResponse(authorization_url)

@app.get("/auth/callback")
async def auth_callback(request: Request):
    state = request.session.get('state')
    flow = Flow.from_client_config(
        CLIENT_CONFIG,
        scopes=SCOPES,
        state=state,
        redirect_uri=os.getenv("GOOGLE_CALLBACK_URL")
    )
    
    flow.fetch_token(authorization_response=str(request.url).replace('http:', 'http:')) # Handle potential proxy issues
    credentials = flow.credentials
    
    request.session['google_token'] = {
        'token': credentials.token,
        'refresh_token': credentials.refresh_token,
        'token_uri': credentials.token_uri,
        'client_id': credentials.client_id,
        'client_secret': credentials.client_secret,
        'scopes': credentials.scopes
    }
    
    return {"message": "Authentication successful", "token_acquired": True}

@app.get("/albums")
async def list_albums(creds: Credentials = Depends(get_credentials)):
    headers = {'Authorization': f'Bearer {creds.token}'}
    response = requests.get('https://photoslibrary.googleapis.com/v1/albums', headers=headers)
    
    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail=response.json())
        
    return response.json()

@app.post("/albums/{album_id}/process")
async def trigger_album_processing(
    album_id: str, 
    background_tasks: BackgroundTasks, 
    creds: Credentials = Depends(get_credentials)
):
    """Trigger background processing of an album to generate face embeddings."""
    background_tasks.add_task(process_album_faces, album_id, creds.token)
    return {"message": f"Processing started for album {album_id}. This will run in the background."}

@app.get("/stats")
async def get_stats():
    """Return number of indexed faces."""
    count = collection.count()
    return {"indexed_faces": count}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
