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
    const formScore = document.getElementById('form-score');
    const formGrade = document.getElementById('form-grade');
    const feedbackText = document.getElementById('feedback-text');
    
    // Camera elements
    const videoElement = document.getElementById('video');
    const videoPlaceholder = document.getElementById('video-placeholder');
    const startCameraBtn = document.getElementById('start-camera-btn');
    
    // Camera state
    let cameraStarted = false;
    
    // Audio alert state
    let audioCtx = null;
    let lastBeepTime = 0;
    
    // Variables
    let selectedExercise = null; // will hold just the id (string)
    let exercisesData = {}; // will hold the info object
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
        initAudioContext();
        const now = Date.now();
        if (now - lastBeepTime < 1000) return; // Limit beep sound frequency to max once per second
        lastBeepTime = now;

        try {
            if (!audioCtx) return;
            const osc = audioCtx.createOscillator();
            const gain = audioCtx.createGain();

            // Sawtooth pitch sweep for clear warning alert beep
            osc.type = 'sawtooth';
            osc.frequency.setValueAtTime(850, audioCtx.currentTime);
            osc.frequency.exponentialRampToValueAtTime(450, audioCtx.currentTime + 0.25);

            gain.gain.setValueAtTime(0.3, audioCtx.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + 0.25);

            osc.connect(gain);
            gain.connect(audioCtx.destination);

            osc.start(audioCtx.currentTime);
            osc.stop(audioCtx.currentTime + 0.25);
        } catch (e) {
            console.warn('Audio alert error:', e);
        }
    }
    
    // Check URL parameters for exercise selection
    const urlParams = new URLSearchParams(window.location.search);
    const preselectedExercise = urlParams.get('exercise');
    
    // Initialize
    fetchExercises();
    
    // Input listeners
    if(repsInput) {
        repsInput.addEventListener('change', () => {
            if(targetRepsDisplay) targetRepsDisplay.textContent = repsInput.value;
        });
    }
    
    // Camera Control Functions
    function startCamera() {
        if (cameraStarted) return;
        if(videoElement) {
            videoElement.src = '/video_feed';
            videoElement.style.display = 'block';
        }
        if (videoPlaceholder) {
            videoPlaceholder.style.display = 'none';
        }
        cameraStarted = true;
    }
    
    function stopCamera() {
        if (!cameraStarted) return;
        if(videoElement) {
            videoElement.src = '';
            videoElement.style.display = 'none';
        }
        if (videoPlaceholder) {
            videoPlaceholder.style.display = 'flex';
        }
        
        fetch('/stop_camera', { method: 'POST' })
            .then(response => response.json())
            .then(data => console.log('Camera stopped:', data))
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
                
                // Populate select
                if(exerciseSelect) {
                    exerciseSelect.innerHTML = '<option value="">Select an exercise...</option>';
                    
                    exercisesList.forEach(exId => {
                        const ex = exercisesData[exId] || {};
                        const option = document.createElement('option');
                        option.value = exId;
                        option.textContent = ex.name || exId.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
                        exerciseSelect.appendChild(option);
                    });
                    
                    // Preselect if requested
                    if (preselectedExercise && exercisesList.includes(preselectedExercise)) {
                        exerciseSelect.value = preselectedExercise;
                        selectedExercise = preselectedExercise;
                        
                        // Set default reps from info
                        if (exercisesData[preselectedExercise] && exercisesData[preselectedExercise].reps) {
                            if(repsInput) repsInput.value = exercisesData[preselectedExercise].reps;
                            if(targetRepsDisplay) targetRepsDisplay.textContent = exercisesData[preselectedExercise].reps;
                        }
                    }
                }
            })
            .catch(error => {
                console.error('Error fetching exercises:', error);
                if(exerciseSelect) exerciseSelect.innerHTML = '<option value="">Error loading exercises</option>';
            });
    }
    
    if (exerciseSelect) {
        exerciseSelect.addEventListener('change', (e) => {
            const val = e.target.value;
            if (val) {
                selectedExercise = val;
                
                // Update default reps if available
                if (exercisesData[val] && exercisesData[val].reps) {
                    if(repsInput) repsInput.value = exercisesData[val].reps;
                    if(targetRepsDisplay) targetRepsDisplay.textContent = exercisesData[val].reps;
                }
            } else {
                selectedExercise = null;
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
                alert('Please select an exercise first from the dropdown.');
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
                    if(exerciseSelect) exerciseSelect.disabled = true;
                    
                    const exName = exercisesData[selectedExercise]?.name || selectedExercise.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
                    if(currentExercise) currentExercise.textContent = exName;
                    if(currentReps) currentReps.textContent = '0';
                    if(formScore) formScore.textContent = '--';
                    if(formGrade) formGrade.textContent = '--';
                    if(feedbackText) feedbackText.textContent = 'Workout started. Get in position.';
                    
                    startStatusCheck();
                } else {
                    alert('Error starting exercise: ' + (data.error || 'Unknown error'));
                }
            })
            .catch(error => {
                console.error('Error starting exercise:', error);
                alert('Error starting exercise. Please try again.');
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
                if(exerciseSelect) exerciseSelect.disabled = false;
                
                stopStatusCheck();
                stopCamera();
                if(feedbackText) feedbackText.textContent = 'Workout completed. Camera stopped.';
            })
            .catch(error => console.error('Error:', error));
    }
    
    // Status checking loop with fast 100ms interval for responsive HUD
    function startStatusCheck() {
        if (statusCheckInterval) clearInterval(statusCheckInterval);
        statusCheckInterval = setInterval(checkStatus, 100);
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
                        currentReps.textContent = data.current_reps !== undefined ? data.current_reps : (data.reps || 0);
                    }
                    
                    if (data.form_score !== undefined && formScore) {
                        formScore.textContent = Math.round(data.form_score);
                        if (formGrade) formGrade.textContent = data.form_grade || data.grade || '--';
                        
                        // Color code score
                        if(data.form_score >= 85) formScore.style.color = 'var(--success-color)';
                        else if(data.form_score >= 70) formScore.style.color = 'var(--warning-color)';
                        else formScore.style.color = 'var(--error-color)';
                    }
                    
                    if (data.feedback && feedbackText) {
                        feedbackText.textContent = data.feedback;
                        const feedbackPanel = document.getElementById('feedback-panel');
                        if (feedbackPanel) {
                            if (data.has_wrong_pose || data.wrong_pose || (data.form_score !== undefined && data.form_score < 75)) {
                                feedbackPanel.style.background = 'rgba(239, 68, 68, 0.2)';
                                feedbackPanel.style.borderColor = '#ef4444';
                                feedbackPanel.style.color = '#fca5a5';
                            } else {
                                feedbackPanel.style.background = 'rgba(16, 185, 129, 0.15)';
                                feedbackPanel.style.borderColor = 'rgba(16, 185, 129, 0.3)';
                                feedbackPanel.style.color = 'var(--text-primary)';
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
                // Ignore fetch errors during polling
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