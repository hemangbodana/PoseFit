document.addEventListener('DOMContentLoaded', function() {
    const dropZone = document.getElementById('drop-zone');
    const videoUpload = document.getElementById('video-upload');
    const fileNameDisplay = document.getElementById('file-name');
    const exerciseTypeSelect = document.getElementById('exercise-type');
    const analyzeBtn = document.getElementById('analyze-btn');
    const uploadForm = document.getElementById('upload-form');
    
    const progressContainer = document.getElementById('progress-container');
    const progressStatus = document.getElementById('progress-status');
    const progressText = document.getElementById('progress-text');
    const progressBar = document.getElementById('progress-bar');
    
    const resultContainer = document.getElementById('result-container');
    const resultVideo = document.getElementById('result-video');
    const resExercise = document.getElementById('res-exercise');
    const resReps = document.getElementById('res-reps');
    const resScore = document.getElementById('res-score');
    const resGrade = document.getElementById('res-grade');
    const resFeedback = document.getElementById('res-feedback');
    const downloadBtn = document.getElementById('download-btn');
    const resetBtn = document.getElementById('reset-btn');

    let exercisesData = {};

    // 1. Fetch Exercises on Load
    fetch('/exercises')
        .then(response => response.json())
        .then(data => {
            exercisesData = data.info || {};
            const exercisesList = data.exercises || [];
            
            exercisesList.forEach(exId => {
                const ex = exercisesData[exId] || {};
                const option = document.createElement('option');
                option.value = exId;
                option.textContent = ex.name || exId.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
                exerciseTypeSelect.appendChild(option);
            });
        })
        .catch(err => {
            console.error('Error fetching exercises:', err);
            exerciseTypeSelect.innerHTML = '<option value="">Error loading exercises</option>';
        });

    // 2. Drag & Drop functionality
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, preventDefaults, false);
    });

    function preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }

    ['dragenter', 'dragover'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => dropZone.classList.add('dragover'), false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => dropZone.classList.remove('dragover'), false);
    });

    dropZone.addEventListener('drop', handleDrop, false);

    function handleDrop(e) {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files.length > 0) {
            videoUpload.files = files;
            updateFileName();
        }
    }

    videoUpload.addEventListener('change', updateFileName);

    function updateFileName() {
        if (videoUpload.files.length > 0) {
            const file = videoUpload.files[0];
            fileNameDisplay.textContent = `Selected: ${file.name} (${(file.size / (1024 * 1024)).toFixed(2)} MB)`;
            checkFormReady();
        } else {
            fileNameDisplay.textContent = '';
            analyzeBtn.disabled = true;
        }
    }

    exerciseTypeSelect.addEventListener('change', checkFormReady);

    function checkFormReady() {
        if (videoUpload.files.length > 0 && exerciseTypeSelect.value) {
            analyzeBtn.disabled = false;
        } else {
            analyzeBtn.disabled = true;
        }
    }

    // 3. Form Submission
    uploadForm.addEventListener('submit', function(e) {
        e.preventDefault();
        if (!videoUpload.files.length || !exerciseTypeSelect.value) return;

        const formData = new FormData();
        formData.append('video', videoUpload.files[0]);
        formData.append('exercise_type', exerciseTypeSelect.value);

        analyzeBtn.disabled = true;
        progressContainer.style.display = 'block';
        progressStatus.textContent = 'Uploading...';
        progressBar.style.width = '10%';
        progressText.textContent = '10%';

        fetch('/api/video/upload', {
            method: 'POST',
            body: formData
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                pollStatus(data.video_id);
            } else {
                alert('Upload failed: ' + (data.error || 'Unknown error'));
                analyzeBtn.disabled = false;
                progressContainer.style.display = 'none';
            }
        })
        .catch(err => {
            console.error(err);
            alert('Upload error. See console.');
            analyzeBtn.disabled = false;
            progressContainer.style.display = 'none';
        });
    });

    // 4. Polling Status
    function pollStatus(videoId) {
        const pollInterval = setInterval(() => {
            fetch(`/api/video/status/${videoId}`)
                .then(res => res.json())
                .then(data => {
                    if (data.status === 'error' || data.status === 'not_found') {
                        clearInterval(pollInterval);
                        const errorMsg = data.error || (data.status === 'not_found' ? 'Video analysis session expired' : 'Video processing encountered an error');
                        alert('Analysis Error: ' + errorMsg);
                        analyzeBtn.disabled = false;
                        progressContainer.style.display = 'none';
                        return;
                    }

                    const progress = data.progress || 0;
                    progressBar.style.width = progress + '%';
                    progressText.textContent = progress + '%';
                    
                    if (data.status === 'processing') {
                        progressStatus.textContent = `Analyzing: ${data.state || 'Processing'}...`;
                        resFeedback.textContent = data.feedback || 'Analyzing...';
                    }

                    if (data.status === 'completed') {
                        clearInterval(pollInterval);
                        progressStatus.textContent = 'Completed!';
                        progressBar.style.width = '100%';
                        progressText.textContent = '100%';
                        
                        setTimeout(() => showResults(data, videoId), 500);
                    }
                })
                .catch(err => {
                    console.error('Polling error', err);
                });
        }, 1000);
    }

    // 5. Show Results
    function showResults(data, videoId) {
        uploadForm.style.display = 'none';
        progressContainer.style.display = 'none';
        resultContainer.style.display = 'block';

        const exName = exercisesData[exerciseTypeSelect.value]?.name || exerciseTypeSelect.value.replace(/_/g, ' ');
        resExercise.textContent = exName;
        resReps.textContent = data.reps || 0;
        resScore.textContent = data.form_score ? Math.round(data.form_score) : '--';
        resGrade.textContent = data.grade || '--';
        resFeedback.textContent = data.feedback || 'Analysis complete.';

        if (data.has_processed_video) {
            resultVideo.src = `/api/video/processed/${videoId}`;
            downloadBtn.href = `/api/video/processed/${videoId}`;
            downloadBtn.setAttribute('download', `PoseFit_Analysis_${exerciseTypeSelect.value}.mp4`);
        } else {
            resultVideo.style.display = 'none';
            downloadBtn.style.display = 'none';
        }
    }

    // 6. Reset
    resetBtn.addEventListener('click', () => {
        uploadForm.reset();
        fileNameDisplay.textContent = '';
        uploadForm.style.display = 'block';
        resultContainer.style.display = 'none';
        analyzeBtn.disabled = true;
        resultVideo.src = '';
    });
});
