# SnapShare AI - Budget-Friendly Photo Search

A high-performance, cost-effective clone of SnapShare AI that uses Google Photos as storage and local AI for face recognition.

## 🚀 Features
- **Modern UI**: Clean, mobile-friendly design using Tailwind CSS and glassmorphism.
- **Selfie Search**: Take a selfie to instantly find all your photos in processed albums.
- **Background Indexing**: AI processing runs in the background so you don't wait.
- **Zero Cloud Costs**: Uses local **ChromaDB** for vector search and **face_recognition** for embeddings.
- **Fast & Lightweight**: Fetches small thumbnails for analysis and high-res for downloading.

## 🛠️ Setup

1. **Prerequisites**:
   - Python 3.10+
   - **Windows Users**: You MUST have [Visual Studio C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) installed to compile `dlib`.
   - Google Cloud Project with Photos Library API enabled.

2. **Environment**:
   Fill in `.env` with your Google credentials:
   ```env
   GOOGLE_CLIENT_ID=...
   GOOGLE_CLIENT_SECRET=...
   GOOGLE_PROJECT_ID=...
   GOOGLE_CALLBACK_URL=http://localhost:8000/auth/callback
   SESSION_SECRET_KEY=...
   ```

3. **Install**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Run**:
   ```bash
   python main.py
   ```
   Open `http://localhost:8000` in your browser.

## 📱 How it works
1. **Login**: Authenticate with Google.
2. **Process**: Go to `/albums` (accessible via UI link) to see your albums. Trigger processing for an album via the backend or a future UI update (currently `POST /albums/{id}/process`).
3. **Find**: Click "Find My Photos" on the homepage, take a selfie, and enjoy the results!

## 🔧 API Reference
- `GET /`: Serves the Frontend.
- `GET /auth/login`: Google OAuth entry.
- `GET /albums`: List user albums.
- `POST /albums/{id}/process`: Index an album's faces in the background.
- `POST /search`: Upload a selfie (multipart/form-data) to find matching photos.
- `GET /stats`: Count total indexed faces in the local database.
