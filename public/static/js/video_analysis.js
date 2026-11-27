document.addEventListener('DOMContentLoaded', function() {
    // DOM Elements
    const dropZone = document.getElementById('drop-zone');
    const dropzoneIdle = document.getElementById('dropzone-idle');
    const dropzoneSelected = document.getElementById('dropzone-selected');
    const videoUpload = document.getElementById('video-upload');
    const fileNameChip = document.getElementById('file-name-chip');
    const fileSizeChip = document.getElementById('file-size-chip');
    const fileRemoveBtn = document.getElementById('file-remove-btn');
    const exerciseTypeSelect = document.getElementById('exercise-type');
    const analyzeBtn = document.getElementById('analyze-btn');
    const uploadForm = document.getElementById('upload-form');
    
    // Progress Elements
    const progressContainer = document.getElementById('progress-container');
    const progressStatus = document.getElementById('progress-status');
    const progressText = document.getElementById('progress-text');
    const progressBar = document.getElementById('progress-bar');
    const stageUpload = document.getElementById('stage-upload');
    const stageProcess = document.getElementById('stage-process');
    const stageRender = document.getElementById('stage-render');
    const connector1 = document.getElementById('connector-1');
    const connector2 = document.getElementById('connector-2');
    
    // Error Banner Elements
    const errorBanner = document.getElementById('error-banner');
    const errorTitle = document.getElementById('error-title');
    const errorDetail = document.getElementById('error-detail');
    const errorCloseBtn = document.getElementById('error-close-btn');

    // Result Elements
    const resultContainer = document.getElementById('result-container');
    const resultVideo = document.getElementById('result-video');
    const resExerciseTitle = document.getElementById('res-exercise-title');
    const resExercise = document.getElementById('res-exercise');
    const resReps = document.getElementById('res-reps');
    const resScore = document.getElementById('res-score');
    const resGrade = document.getElementById('res-grade');
    const resGradeBadge = document.getElementById('res-grade-badge');
    const resGradeDesc = document.getElementById('res-grade-desc');
    const resFeedback = document.getElementById('res-feedback');
    const downloadBtn = document.getElementById('download-btn');
    const resetBtn = document.getElementById('reset-btn');

    let exercisesData = {};
    let pollInterval = null;

    // Helper: Show Inline Error
    function showError(title, detail) {
        if (errorBanner) {
            errorTitle.textContent = title || 'Analysis Error';
            errorDetail.textContent = detail || 'An unexpected error occurred during processing.';
            errorBanner.style.display = 'flex';
        }
        if (window.showToast) {
            window.showToast(detail || title, 'error', title);
        }
    }

    function clearError() {
        if (errorBanner) {
            errorBanner.style.display = 'none';
        }
    }

    if (errorCloseBtn) {
        errorCloseBtn.addEventListener('click', clearError);
    }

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
            showError('Network Error', 'Failed to load exercises catalog. Ensure server is running.');
        });

    // 2. Drag & Drop Event Handlers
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
        if (files && files.length > 0) {
            validateAndAssignFile(files[0]);
        }
    }

    videoUpload.addEventListener('change', function() {
        if (this.files && this.files.length > 0) {
            validateAndAssignFile(this.files[0]);
        }
    });

    function validateAndAssignFile(file) {
        clearError();
        const validExtensions = ['mp4', 'avi', 'mov', 'webm'];
        const ext = file.name.split('.').pop().toLowerCase();
        
        if (!validExtensions.includes(ext)) {
            showError('Invalid File Format', `Unsupported video format (.${ext}). Please select an MP4, MOV, AVI, or WEBM video.`);
            resetFileInput();
            return;
        }

        const maxSizeBytes = 100 * 1024 * 1024;
        if (file.size > maxSizeBytes) {
            showError('File Too Large', `Video size is ${(file.size / (1024 * 1024)).toFixed(1)} MB. Maximum allowed size is 100 MB.`);
            resetFileInput();
            return;
        }

        // Show selected state
        fileNameChip.textContent = file.name;
        fileSizeChip.textContent = `${(file.size / (1024 * 1024)).toFixed(2)} MB • ${ext.toUpperCase()}`;
        dropzoneIdle.style.display = 'none';
        dropzoneSelected.style.display = 'block';

        checkFormReady();
    }

    function resetFileInput() {
        videoUpload.value = '';
        dropzoneIdle.style.display = 'block';
        dropzoneSelected.style.display = 'none';
        checkFormReady();
    }

    if (fileRemoveBtn) {
        fileRemoveBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            resetFileInput();
        });
    }

    exerciseTypeSelect.addEventListener('change', checkFormReady);

    function checkFormReady() {
        const hasFile = videoUpload.files && videoUpload.files.length > 0;
        const hasExercise = !!exerciseTypeSelect.value;
        analyzeBtn.disabled = !(hasFile && hasExercise);
    }

    // 3. Form Submission
    uploadForm.addEventListener('submit', function(e) {
        e.preventDefault();
        if (!videoUpload.files.length || !exerciseTypeSelect.value) return;

        clearError();
        const formData = new FormData();
        formData.append('video', videoUpload.files[0]);
        formData.append('exercise_type', exerciseTypeSelect.value);

        analyzeBtn.disabled = true;
        progressContainer.style.display = 'block';
        updateProgress(10, 'Uploading video to local kinematic engine...', 1);

        fetch('/api/video/upload', {
            method: 'POST',
            body: formData
        })
        .then(response => response.json())
        .then(data => {
            if (data.success && data.video_id) {
                updateProgress(25, 'Video received. Tracking keypoints...', 2);
                pollStatus(data.video_id);
            } else {
                const msg = data.error || 'Server rejected video upload.';
                showError('Upload Failed', msg);
                analyzeBtn.disabled = false;
                progressContainer.style.display = 'none';
            }
        })
        .catch(err => {
            console.error('Upload Error:', err);
            showError('Connection Error', 'Failed to reach local server during video upload.');
            analyzeBtn.disabled = false;
            progressContainer.style.display = 'none';
        });
    });

    // 4. Update Progress Stages
    function updateProgress(percent, statusMessage, stage) {
        progressBar.style.width = `${percent}%`;
        progressText.textContent = `${Math.round(percent)}%`;
        progressStatus.textContent = statusMessage;

        if (stage >= 1) {
            stageUpload.classList.add('active');
        }
        if (stage >= 2) {
            stageUpload.classList.add('completed');
            connector1.classList.add('active');
            stageProcess.classList.add('active');
        }
        if (stage >= 3) {
            stageProcess.classList.add('completed');
            connector2.classList.add('active');
            stageRender.classList.add('active');
        }
    }

    // 5. Polling Status
    function pollStatus(videoId) {
        if (pollInterval) clearInterval(pollInterval);

        pollInterval = setInterval(() => {
            fetch(`/api/video/status/${videoId}`)
                .then(res => res.json())
                .then(data => {
                    if (data.status === 'error' || data.status === 'not_found') {
                        clearInterval(pollInterval);
                        const errorMsg = data.error || (data.status === 'not_found' ? 'Analysis session expired. Please re-upload.' : 'Video analysis encountered a processing error.');
                        showError('Kinematic Analysis Error', errorMsg);
                        analyzeBtn.disabled = false;
                        progressContainer.style.display = 'none';
                        return;
                    }

                    const progress = data.progress || 0;
                    
                    if (data.status === 'processing') {
                        const currentStage = progress < 70 ? 2 : 3;
                        const statusDesc = data.state ? `Analyzing: ${data.state}` : 'Computing 2D joint angles & planar kinematics...';
                        updateProgress(progress, statusDesc, currentStage);
                    }

                    if (data.status === 'completed') {
                        clearInterval(pollInterval);
                        stageRender.classList.add('completed');
                        updateProgress(100, 'Kinematic analysis complete!', 3);
                        setTimeout(() => showResults(data, videoId), 600);
                    }
                })
                .catch(err => {
                    console.error('Polling error:', err);
                });
        }, 800);
    }

    // 6. Show Results
    function showResults(data, videoId) {
        document.getElementById('upload-panel').style.display = 'none';
        resultContainer.style.display = 'block';

        const exName = exercisesData[exerciseTypeSelect.value]?.name || exerciseTypeSelect.value.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
        resExerciseTitle.textContent = `${exName} Biomechanical Report`;
        resExercise.textContent = exName;
        resReps.textContent = data.reps !== undefined ? data.reps : 0;
        
        const score = data.form_score ? Math.round(data.form_score) : 0;
        resScore.textContent = `${score}%`;

        // Performance Grade
        const grade = (data.grade || 'A').toUpperCase();
        resGrade.textContent = grade;
        
        // Grade badge styling
        resGradeBadge.className = 'kpi-grade-badge';
        if (grade.startsWith('A')) {
            resGradeBadge.classList.add('grade-a');
            resGradeDesc.textContent = 'Excellent Biomechanics';
        } else if (grade.startsWith('B')) {
            resGradeBadge.classList.add('grade-b');
            resGradeDesc.textContent = 'Good Form, Minor Deviations';
        } else if (grade.startsWith('C')) {
            resGradeBadge.classList.add('grade-c');
            resGradeDesc.textContent = 'Fair, Needs Range Control';
        } else {
            resGradeBadge.classList.add('grade-d');
            resGradeDesc.textContent = 'Improper Mechanics';
        }

        // AI Feedback
        resFeedback.textContent = data.feedback || 'Consistent range of motion detected across all counted repetitions.';

        // Annotated Video
        if (data.has_processed_video) {
            resultVideo.src = `/api/video/processed/${videoId}`;
            downloadBtn.href = `/api/video/processed/${videoId}`;
            downloadBtn.setAttribute('download', `PoseFit_${exerciseTypeSelect.value}_analyzed.mp4`);
            resultVideo.style.display = 'block';
            downloadBtn.style.display = 'inline-flex';
        } else {
            resultVideo.style.display = 'none';
            downloadBtn.style.display = 'none';
        }

        if (window.showToast) {
            window.showToast(`Analysis complete: ${data.reps || 0} reps counted!`, 'success', 'Done');
        }
    }

    // 7. Reset Form
    resetBtn.addEventListener('click', () => {
        if (pollInterval) clearInterval(pollInterval);
        uploadForm.reset();
        resetFileInput();
        clearError();
        
        // Reset progress indicators
        progressBar.style.width = '0%';
        progressText.textContent = '0%';
        stageUpload.className = 'stage-step active';
        stageProcess.className = 'stage-step';
        stageRender.className = 'stage-step';
        connector1.className = 'stage-connector';
        connector2.className = 'stage-connector';

        resultVideo.pause();
        resultVideo.src = '';
        
        document.getElementById('upload-panel').style.display = 'block';
        resultContainer.style.display = 'none';
        progressContainer.style.display = 'none';
        analyzeBtn.disabled = true;
    });
});
