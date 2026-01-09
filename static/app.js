let stream = null;
const video = document.getElementById('video');
const canvas = document.getElementById('canvas');
const captureBtn = document.getElementById('capture-btn');
const landing = document.getElementById('landing');
const cameraSection = document.getElementById('camera-section');
const resultsSection = document.getElementById('results-section');
const resultsGrid = document.getElementById('results-grid');
const loading = document.getElementById('loading');
const noResults = document.getElementById('no-results');

async function startSearch() {
    landing.classList.add('hidden');
    cameraSection.classList.remove('hidden');

    try {
        stream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: 'user' },
            audio: false
        });
        video.srcObject = stream;
    } catch (err) {
        console.error("Camera access denied:", err);
        alert("Please allow camera access to use this feature.");
        resetSearch();
    }
}

function stopCamera() {
    if (stream) {
        stream.getTracks().forEach(track => track.stop());
    }
}

captureBtn.addEventListener('click', () => {
    // 1. Capture the image from video
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext('2d').drawImage(video, 0, 0);

    stopCamera();
    cameraSection.classList.add('hidden');
    resultsSection.classList.remove('hidden');

    // 2. Convert to blob and send to backend
    canvas.toBlob((blob) => {
        performSearch(blob);
    }, 'image/jpeg', 0.8);
});

async function performSearch(blob) {
    loading.classList.remove('hidden');
    resultsGrid.innerHTML = '';
    noResults.classList.add('hidden');

    const formData = new FormData();
    formData.append('file', blob, 'selfie.jpg');

    try {
        const response = await fetch('/search', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const errorData = await response.json();
            if (response.status === 400 && errorData.detail === "No face detected in selfie.") {
                alert("No face detected! Please take a clearer photo of your face.");
            } else {
                throw new Error(errorData.detail || 'Search failed');
            }
            loading.classList.add('hidden');
            resetSearch();
            return;
        }

        const data = await response.json();
        const matches = data.matches;

        loading.classList.add('hidden');

        if (matches.length === 0) {
            noResults.classList.remove('hidden');
        } else {
            renderResults(matches);
        }
    } catch (err) {
        loading.classList.add('hidden');
        console.error(err);
        alert("Something went wrong during search. Check console.");
    }
}

function renderResults(matches) {
    matches.forEach(match => {
        const card = document.createElement('div');
        card.className = "glass p-3 rounded-2xl shadow-sm hover:shadow-xl transition group";

        card.innerHTML = `
            <div class="aspect-square rounded-xl overflow-hidden mb-3 bg-slate-100">
                <img src="${match.thumbnail_url}" class="w-full h-full object-cover transition duration-500 group-hover:scale-110" alt="Match">
            </div>
            <div class="flex items-center justify-between">
                <div>
                   <p class="text-xs font-semibold text-slate-400 uppercase tracking-widest">${(match.confidence * 100).toFixed(0)}% Match</p>
                </div>
                <button onclick="downloadImage('${match.direct_url}', '${match.filename}')" class="w-10 h-10 bg-indigo-50 text-indigo-600 rounded-full flex items-center justify-center hover:bg-indigo-600 hover:text-white transition">
                    <i class="fas fa-download"></i>
                </button>
            </div>
        `;
        resultsGrid.appendChild(card);
    });
}

function downloadImage(url, filename) {
    // In Google Photos, we can append =d to force a download
    const downloadUrl = `${url}=d`;
    const link = document.createElement('a');
    link.href = downloadUrl;
    link.download = filename || 'snapshare_photo.jpg';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
}

function resetSearch() {
    stopCamera();
    landing.classList.remove('hidden');
    cameraSection.classList.add('hidden');
    resultsSection.classList.add('hidden');
    noResults.classList.add('hidden');
}
