document.addEventListener('DOMContentLoaded', function() {
    // Elements
    const exerciseSelect = document.getElementById('exercise-select');
    const startBtn = document.getElementById('start-btn');
    const stopBtn = document.getElementById('stop-btn');
    const repsInput = document.getElementById('reps');
    const setsInput = document.getElementById('sets');
    
    const currentExercise = document.getElementById('current-exercise');
    const currentReps = document.getElementById('current-reps');
    const targetRepsDisplay = document.getElementById('target-reps-display');
    const repProgressBar = document.getElementById('rep-progress-bar');
    const formScore = document.getElementById('form-score');
    const formGrade = document.getElementById('form-grade');
    const gradePillContainer = document.getElementById('grade-pill-container');
    const feedbackText = document.getElementById('feedback-text');
    const feedbackPanel = document.getElementById('feedback-panel');
    const exerciseTip = document.getElementById('exercise-tip');
    
    // Camera elements
    const videoElement = document.getElementById('video');
    const videoPlaceholder = document.getElementById('video-placeholder');
    const startCameraBtn = document.getElementById('start-camera-btn');
    const hudTopBar = document.getElementById('hud-top-bar');
    const soundToggleBtn = document.getElementById('sound-toggle-btn');
    const soundIcon = document.getElementById('sound-icon');
    
    // Camera state
    let cameraStarted = false;
    let isSoundEnabled = true;
    
    // Audio alert state
    let audioCtx = null;
    let lastBeepTime = 0;
    
    // Variables
    let selectedExercise = null;
    let exercisesData = {};
    let workoutRunning = false;
    let statusCheckInterval = null;

    // Web Audio API initializer & sound generator for wrong pose alert
    function initAudioContext() {
        if (!audioCtx) {
            const AudioContextClass = window.AudioContext || window.webkitAudioContext;
            if (AudioContextClass) {
                audioCtx = new AudioContextClass();
            }
        }
        if (audioCtx && audioCtx.state === 'suspended') {
            audioCtx.resume();
        }
    }

    function playBeepSound() {
        if (!isSoundEnabled) return;
        initAudioContext();
        const now = Date.now();
        if (now - lastBeepTime < 1000) return; // Limit beep sound frequency
        lastBeepTime = now;

        try {
            if (!audioCtx) return;
            const osc = audioCtx.createOscillator();
            const gain = audioCtx.createGain();

            osc.type = 'sawtooth';
            osc.frequency.setValueAtTime(850, audioCtx.currentTime);
            osc.frequency.exponentialRampToValueAtTime(450, audioCtx.currentTime + 0.25);

            gain.gain.setValueAtTime(0.25, audioCtx.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + 0.25);

            osc.connect(gain);
            gain.connect(audioCtx.destination);

            osc.start(audioCtx.currentTime);
            osc.stop(audioCtx.currentTime + 0.25);
        } catch (e) {
            console.warn('Audio alert error:', e);
        }
    }

    // Sound toggle button listener
    if (soundToggleBtn && soundIcon) {
        soundToggleBtn.addEventListener('click', () => {
            isSoundEnabled = !isSoundEnabled;
            if (isSoundEnabled) {
                soundIcon.className = 'fa-solid fa-volume-high';
                if (window.showToast) window.showToast('Audio form alert enabled', 'info');
            } else {
                soundIcon.className = 'fa-solid fa-volume-xmark';
                if (window.showToast) window.showToast('Audio form alert muted', 'warning');
            }
        });
    }
    
    // Check URL parameters for exercise selection
    const urlParams = new URLSearchParams(window.location.search);
    const preselectedExercise = urlParams.get('exercise');
    
    // Initialize
    fetchExercises();
    
    // Input listeners
    if (repsInput) {
        repsInput.addEventListener('input', () => {
            const val = parseInt(repsInput.value) || 10;
            if (targetRepsDisplay) targetRepsDisplay.textContent = val;
            updateRepProgress();
        });
    }

    function updateRepProgress() {
        if (!repProgressBar || !repsInput) return;
        const current = parseInt(currentReps ? currentReps.textContent : '0') || 0;
        const target = parseInt(repsInput.value) || 10;
        const percent = Math.min(100, Math.round((current / target) * 100));
        repProgressBar.style.width = `${percent}%`;
    }
    
    // Camera Control Functions
    function startCamera() {
        if (cameraStarted) return;
        if (videoElement) {
            videoElement.src = '/video_feed';
            videoElement.style.display = 'block';
        }
        if (videoPlaceholder) {
            videoPlaceholder.style.display = 'none';
        }
        if (hudTopBar) {
            hudTopBar.style.display = 'flex';
        }
        cameraStarted = true;
    }
    
    function stopCamera() {
        if (!cameraStarted) return;
        if (videoElement) {
            videoElement.src = '';
            videoElement.style.display = 'none';
        }
        if (videoPlaceholder) {
            videoPlaceholder.style.display = 'flex';
        }
        if (hudTopBar) {
            hudTopBar.style.display = 'none';
        }
        
        fetch('/stop_camera', { method: 'POST' })
            .catch(error => console.error('Error stopping camera:', error));
            
        cameraStarted = false;
    }
    
    if (startCameraBtn) {
        startCameraBtn.addEventListener('click', startCamera);
    }
    
    // Fetch Exercises
    function fetchExercises() {
        fetch('/exercises')
            .then(response => response.json())
            .then(data => {
                exercisesData = data.info || {};
                const exercisesList = data.exercises || [];
                
                if (exerciseSelect) {
                    exerciseSelect.innerHTML = '<option value="">Select an exercise...</option>';
                    
                    exercisesList.forEach(exId => {
                        const ex = exercisesData[exId] || {};
                        const option = document.createElement('option');
                        option.value = exId;
                        option.textContent = ex.name || exId.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
                        exerciseSelect.appendChild(option);
                    });
                    
                    if (preselectedExercise && exercisesList.includes(preselectedExercise)) {
                        exerciseSelect.value = preselectedExercise;
                        selectedExercise = preselectedExercise;
                        updateExerciseDetails(preselectedExercise);
                    }
                }
            })
            .catch(error => {
                console.error('Error fetching exercises:', error);
                if (exerciseSelect) exerciseSelect.innerHTML = '<option value="">Error loading exercises</option>';
            });
    }

    function updateExerciseDetails(exId) {
        const ex = exercisesData[exId] || {};
        const exName = ex.name || exId.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
        if (currentExercise) currentExercise.textContent = exName;
        if (exerciseTip) {
            exerciseTip.textContent = ex.description || 'Position camera at body height. Execute full controlled repetitions.';
        }
        if (ex.reps && repsInput) {
            repsInput.value = ex.reps;
            if (targetRepsDisplay) targetRepsDisplay.textContent = ex.reps;
        }
    }
    
    if (exerciseSelect) {
        exerciseSelect.addEventListener('change', (e) => {
            const val = e.target.value;
            if (val) {
                selectedExercise = val;
                updateExerciseDetails(val);
            } else {
                selectedExercise = null;
                if (currentExercise) currentExercise.textContent = 'None Selected';
                if (exerciseTip) exerciseTip.textContent = 'Ensure your body is fully visible in frame with proper lighting.';
            }
        });
    }
    
    // Start/Stop Workout
    if (startBtn) {
        startBtn.addEventListener('click', function() {
            initAudioContext();

            if (!selectedExercise && exerciseSelect && exerciseSelect.value) {
                selectedExercise = exerciseSelect.value;
            }

            if (!selectedExercise) {
                if (window.showToast) {
                    window.showToast('Please select an exercise from the dropdown first.', 'warning', 'Exercise Required');
                }
                return;
            }
            
            if (!cameraStarted) {
                startCamera();
            }
            
            const sets = parseInt(setsInput ? setsInput.value : "1");
            const reps = parseInt(repsInput ? repsInput.value : "10");
            
            fetch('/start_exercise', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    exercise_type: selectedExercise,
                    exercise: selectedExercise,
                    sets: sets,
                    reps: reps
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    workoutRunning = true;
                    startBtn.disabled = true;
                    stopBtn.disabled = false;
                    if (exerciseSelect) exerciseSelect.disabled = true;
                    if (repsInput) repsInput.disabled = true;
                    
                    const exName = exercisesData[selectedExercise]?.name || selectedExercise.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
                    if (currentExercise) currentExercise.textContent = exName;
                    if (currentReps) currentReps.textContent = '0';
                    if (repProgressBar) repProgressBar.style.width = '0%';
                    if (formScore) formScore.textContent = '--';
                    if (formGrade) formGrade.textContent = '--';
                    if (feedbackText) feedbackText.textContent = 'Workout tracking active. Get in starting position.';
                    
                    if (window.showToast) {
                        window.showToast(`Tracking started for ${exName}. Target: ${reps} reps`, 'success', 'Session Active');
                    }
                    startStatusCheck();
                } else {
                    const msg = data.error || 'Failed to initialize exercise engine.';
                    if (window.showToast) window.showToast(msg, 'error', 'Start Error');
                }
            })
            .catch(error => {
                console.error('Error starting exercise:', error);
                if (window.showToast) window.showToast('Connection error starting workout.', 'error');
            });
        });
    }
    
    if (stopBtn) {
        stopBtn.addEventListener('click', function() {
            stopWorkout();
        });
    }
    
    function stopWorkout() {
        if (!workoutRunning) {
            stopCamera();
            return;
        }
        
        fetch('/stop_exercise', { method: 'POST' })
            .then(response => response.json())
            .then(data => {
                workoutRunning = false;
                startBtn.disabled = false;
                stopBtn.disabled = true;
                if (exerciseSelect) exerciseSelect.disabled = false;
                if (repsInput) repsInput.disabled = false;
                
                stopStatusCheck();
                stopCamera();
                if (feedbackText) feedbackText.textContent = 'Workout saved to SQLite database. Camera stopped.';
                if (window.showToast) window.showToast('Workout session completed and saved to history!', 'success', 'Saved');
            })
            .catch(error => console.error('Error:', error));
    }
    
    // Status checking loop with 100ms interval for responsive HUD
    function startStatusCheck() {
        if (statusCheckInterval) clearInterval(statusCheckInterval);
        statusCheckInterval = setInterval(checkStatus, 120);
    }
    
    function stopStatusCheck() {
        if (statusCheckInterval) {
            clearInterval(statusCheckInterval);
            statusCheckInterval = null;
        }
    }
    
    function checkStatus() {
        fetch('/get_status')
            .then(response => response.json())
            .then(data => {
                if (data.is_running || data.exercise_running) {
                    if (currentReps) {
                        const count = data.current_reps !== undefined ? data.current_reps : (data.reps || 0);
                        currentReps.textContent = count;
                        updateRepProgress();
                    }
                    
                    if (data.form_score !== undefined && formScore) {
                        const scoreVal = Math.round(data.form_score);
                        formScore.textContent = `${scoreVal}%`;
                        
                        const gradeVal = (data.form_grade || data.grade || '--').toUpperCase();
                        if (formGrade) formGrade.textContent = gradeVal;
                        
                        if (gradePillContainer) {
                            if (gradeVal.startsWith('A')) {
                                gradePillContainer.style.background = 'var(--success-subtle)';
                                gradePillContainer.style.color = 'var(--success-color)';
                                gradePillContainer.style.borderColor = 'var(--success-color)';
                            } else if (gradeVal.startsWith('B')) {
                                gradePillContainer.style.background = 'var(--info-subtle)';
                                gradePillContainer.style.color = 'var(--info-color)';
                                gradePillContainer.style.borderColor = 'var(--info-color)';
                            } else if (gradeVal.startsWith('C')) {
                                gradePillContainer.style.background = 'var(--warning-subtle)';
                                gradePillContainer.style.color = 'var(--warning-color)';
                                gradePillContainer.style.borderColor = 'var(--warning-color)';
                            } else if (gradeVal.startsWith('D') || gradeVal.startsWith('F')) {
                                gradePillContainer.style.background = 'var(--error-subtle)';
                                gradePillContainer.style.color = 'var(--error-color)';
                                gradePillContainer.style.borderColor = 'var(--error-color)';
                            }
                        }
                    }
                    
                    if (data.feedback && feedbackText) {
                        feedbackText.textContent = data.feedback;
                        if (feedbackPanel) {
                            if (data.has_wrong_pose || data.wrong_pose || (data.form_score !== undefined && data.form_score < 75)) {
                                feedbackPanel.style.borderLeftColor = 'var(--error-color)';
                                feedbackPanel.style.background = 'var(--error-subtle)';
                            } else {
                                feedbackPanel.style.borderLeftColor = 'var(--primary-color)';
                                feedbackPanel.style.background = 'var(--surface-light)';
                            }
                        }
                    }

                    // Trigger beep alert if wrong pose detected
                    if (data.has_wrong_pose || data.wrong_pose) {
                        playBeepSound();
                    }
                }
            })
            .catch(error => {
                // Ignore transient network errors during rapid polling
            });
    }
    
    // Stop camera when leaving page
    function cleanupOnLeave() {
        if (videoElement) {
            videoElement.src = '';
        }
        if (cameraStarted) {
            navigator.sendBeacon('/stop_camera');
            cameraStarted = false;
        }
        if (workoutRunning) {
            navigator.sendBeacon('/stop_exercise');
            workoutRunning = false;
        }
    }
    window.addEventListener('beforeunload', cleanupOnLeave);
    window.addEventListener('pagehide', cleanupOnLeave);
});
