document.addEventListener('DOMContentLoaded', () => {
    const orb = document.getElementById('anima-orb');
    const statusText = document.getElementById('status-text');
    const subtitleText = document.getElementById('subtitle-text');
    const callTimer = document.getElementById('call-timer');
    const micBtn = document.getElementById('mic-btn');
    const micBtnText = document.getElementById('mic-btn-text');
    const closeBtn = document.getElementById('close-btn');
    const topCloseBtn = document.getElementById('top-close-btn');
    const langTriggerBtn = document.getElementById('lang-trigger-btn');
    const currentLangFlag = document.getElementById('current-lang-flag');
    const currentLangText = document.getElementById('current-lang-text');
    
    const userMsgBox = document.getElementById('user-msg-box');
    const userMsgText = document.getElementById('user-msg-text');
    const agentMsgBox = document.getElementById('agent-msg-box');
    const agentMsgText = document.getElementById('agent-msg-text');

    let stateIndex = 0;
    let selectedLanguage = 'en';
    let isAwakeFrontend = false;
    let timerInterval = null;
    let secondsElapsed = 0;
    let currentAudio = null;
    let currentTypeWriter = null;
    let globalAudioStream = null;

    let mediaRecorder = null;
    let audioChunks = [];
    let audioContext = null;
    let analyser = null;
    let silenceTimer = null;
    let volumeInterval = null;
    let isAutoListening = false;
    let hasSpoken = false;
    let maxRecordTimer = null;
    let currentRequestId = 0;

    function stopActivePlayback() {
        if (currentAudio) {
            currentAudio.pause();
            currentAudio.currentTime = 0;
            currentAudio = null;
        }
        if (currentTypeWriter) {
            clearInterval(currentTypeWriter);
            currentTypeWriter = null;
        }
    }

    function formatTime(sec) {
        const h = Math.floor(sec / 3600).toString().padStart(2, '0');
        const m = Math.floor((sec % 3600) / 60).toString().padStart(2, '0');
        const s = (sec % 60).toString().padStart(2, '0');
        return `${h}:${m}:${s}`;
    }

    function startCallTimer() {
        if (timerInterval) clearInterval(timerInterval);
        secondsElapsed = 0;
        if (callTimer) callTimer.textContent = "00:00:00";
        timerInterval = setInterval(() => {
            secondsElapsed++;
            if (callTimer) callTimer.textContent = formatTime(secondsElapsed);
        }, 1000);
    }

    function setOrbState(newStateIndex, customHeader = null, customSub = null) {
        stateIndex = newStateIndex;
        if (!orb) return;

        // Remove old states
        orb.className = 'orb';

        if (stateIndex === 0) { // Standby / Ready
            orb.classList.add('idle');
            if (statusText) statusText.innerText = customHeader || 'Standby';
            if (subtitleText) subtitleText.innerText = customSub || 'Say "Hey Gopu" or click Connect to start';
            if (micBtnText) micBtnText.innerText = "Connect Consultation";
            if (closeBtn) closeBtn.style.display = 'none';
            if (topCloseBtn) topCloseBtn.style.display = 'none';
        } 
        else if (stateIndex === 1) { // Listening
            orb.classList.add('listening');
            if (statusText) statusText.innerText = customHeader || 'Listening...';
            if (subtitleText) subtitleText.innerText = customSub || 'Speak clearly about your animal...';
            if (micBtnText) micBtnText.innerText = "Mute / Pause";
            if (closeBtn) closeBtn.style.display = 'flex';
            if (topCloseBtn) topCloseBtn.style.display = 'inline-block';
        } 
        else if (stateIndex === 2) { // Processing / Thinking
            orb.classList.add('processing');
            if (statusText) statusText.innerText = customHeader || 'Processing...';
            if (subtitleText) subtitleText.innerText = customSub || 'Dr. Gopu is analyzing veterinary data...';
            if (closeBtn) closeBtn.style.display = 'flex';
            if (topCloseBtn) topCloseBtn.style.display = 'inline-block';
        } 
        else if (stateIndex === 3) { // Speaking
            orb.classList.add('speaking');
            if (statusText) statusText.innerText = customHeader || 'Dr. Gopu';
            if (subtitleText) subtitleText.innerText = customSub || 'Replying... (Press Space or Tap Circle to Interrupt)';
            if (closeBtn) closeBtn.style.display = 'flex';
            if (topCloseBtn) topCloseBtn.style.display = 'inline-block';
        }
    }

    function silentRestartRecording() {
        if (mediaRecorder && mediaRecorder.state !== 'inactive') {
            mediaRecorder.onstop = () => {
                stopVolumeMonitor();
                if (isAutoListening) {
                    setTimeout(() => startRecording(), 100);
                }
            };
            mediaRecorder.stop();
        }
    }

    function startVolumeMonitor() {
        hasSpoken = false;
        if (silenceTimer) { clearTimeout(silenceTimer); silenceTimer = null; }
        if (maxRecordTimer) { clearTimeout(maxRecordTimer); maxRecordTimer = null; }
        if (volumeInterval) clearInterval(volumeInterval);

        const maxDuration = isAwakeFrontend ? 20000 : 4500;
        maxRecordTimer = setTimeout(() => {
            if (mediaRecorder && mediaRecorder.state === 'recording') {
                if (!hasSpoken) {
                    silentRestartRecording();
                } else {
                    stopRecording();
                }
            }
        }, maxDuration);

        if (!analyser) return;
        const dataArray = new Uint8Array(analyser.frequencyBinCount);
        let baseline = 15;
        let consecutiveSpeechFrames = 0;

        volumeInterval = setInterval(() => {
            if (!mediaRecorder || mediaRecorder.state !== 'recording') return;

            analyser.getByteFrequencyData(dataArray);
            let maxPeak = 0;
            for (let i = 0; i < dataArray.length; i++) {
                if (dataArray[i] > maxPeak) maxPeak = dataArray[i];
            }

            if (!hasSpoken && maxPeak < 40) {
                baseline = Math.max(8, Math.min(32, baseline * 0.9 + maxPeak * 0.1));
            }

            const speechThreshold = isAwakeFrontend ? Math.max(45, baseline + 18) : Math.max(24, baseline + 10);
            const silenceThreshold = isAwakeFrontend ? Math.max(38, baseline + 14) : Math.max(16, baseline + 4);

            if (maxPeak > speechThreshold) {
                consecutiveSpeechFrames++;
                if (consecutiveSpeechFrames > 2) {
                    hasSpoken = true;
                    if (subtitleText && isAwakeFrontend && stateIndex === 1) subtitleText.textContent = "Detecting voice...";
                    if (silenceTimer) { clearTimeout(silenceTimer); silenceTimer = null; }
                }
            } else {
                consecutiveSpeechFrames = 0;
                if (hasSpoken && maxPeak <= silenceThreshold) {
                    if (!silenceTimer) {
                        const silenceWait = isAwakeFrontend ? 900 : 600;
                        silenceTimer = setTimeout(() => {
                            stopRecording();
                        }, silenceWait);
                    }
                }
            }
        }, 80);
    }

    function stopVolumeMonitor() {
        if (volumeInterval) { clearInterval(volumeInterval); volumeInterval = null; }
        if (silenceTimer) { clearTimeout(silenceTimer); silenceTimer = null; }
        if (maxRecordTimer) { clearTimeout(maxRecordTimer); maxRecordTimer = null; }
    }

    async function startRecording() {
        try {
            stopActivePlayback();

            if (!globalAudioStream) {
                if (subtitleText) subtitleText.textContent = "Requesting mic permission...";
                globalAudioStream = await navigator.mediaDevices.getUserMedia({ audio: true });
            }
            if (!audioContext) {
                audioContext = new (window.AudioContext || window.webkitAudioContext)();
                const source = audioContext.createMediaStreamSource(globalAudioStream);
                analyser = audioContext.createAnalyser();
                analyser.fftSize = 512;
                source.connect(analyser);
            }
            if (audioContext.state === 'suspended') {
                await audioContext.resume();
            }

            mediaRecorder = new MediaRecorder(globalAudioStream, { mimeType: 'audio/webm' });
            audioChunks = [];

            mediaRecorder.ondataavailable = (e) => {
                if (e.data.size > 0) {
                    audioChunks.push(e.data);
                }
            };

            mediaRecorder.onstop = async () => {
                stopVolumeMonitor();
                const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });
                await sendAudioToBackend(audioBlob);
            };

            mediaRecorder.start();
            if (isAwakeFrontend) {
                setOrbState(1, "Listening...", "Speak clearly about your animal...");
            } else {
                setOrbState(0, "Standby", 'Say "Hey Gopu" or click Connect to start');
            }
            startVolumeMonitor();

        } catch (err) {
            console.error("Error accessing microphone:", err);
            if (statusText) statusText.textContent = "Mic Blocked";
            if (subtitleText) subtitleText.textContent = "Check browser mic permissions";
        }
    }

    function stopRecording() {
        if (mediaRecorder && mediaRecorder.state !== 'inactive') {
            mediaRecorder.stop();
            if (isAwakeFrontend) {
                setOrbState(2, "Processing...", "Analyzing veterinary databases...");
            } else {
                setOrbState(2, "Checking...", "Verifying wake word...");
            }
        }
    }

    function playAlexaChime() {
        try {
            const ctx = audioContext || new (window.AudioContext || window.webkitAudioContext)();
            if (ctx.state === 'suspended') ctx.resume();
            
            const now = ctx.currentTime;
            const osc1 = ctx.createOscillator();
            const gain1 = ctx.createGain();
            osc1.type = 'sine';
            osc1.frequency.setValueAtTime(659.25, now);
            gain1.gain.setValueAtTime(0.5, now);
            gain1.gain.exponentialRampToValueAtTime(0.001, now + 0.2);
            osc1.connect(gain1);
            gain1.connect(ctx.destination);
            osc1.start(now);
            osc1.stop(now + 0.2);
            
            const osc2 = ctx.createOscillator();
            const gain2 = ctx.createGain();
            osc2.type = 'sine';
            osc2.frequency.setValueAtTime(880, now + 0.12);
            gain2.gain.setValueAtTime(0.6, now + 0.12);
            gain2.gain.exponentialRampToValueAtTime(0.001, now + 0.6);
            osc2.connect(gain2);
            gain2.connect(ctx.destination);
            osc2.start(now + 0.12);
            osc2.stop(now + 0.6);
        } catch (e) {
            console.log("Chime error:", e);
        }
    }

    function showLanguageModal() {
        isAutoListening = false;
        stopRecording();
        const languageModal = document.getElementById('language-modal');
        if (languageModal) {
            languageModal.style.display = 'flex';
        }
    }

    async function wakeUpAndStartConsultation(audioBlobOrNull = null, greetingText = null) {
        if (isAwakeFrontend) return;
        stopActivePlayback();
        playAlexaChime();

        isAwakeFrontend = true;
        startCallTimer();
        showLanguageModal();
    }

    async function sendAudioToBackend(audioBlob) {
        currentRequestId++;
        const myRequestId = currentRequestId;

        const reader = new FileReader();
        reader.readAsDataURL(audioBlob);
        reader.onloadend = async () => {
            try {
                const base64Audio = reader.result.split(',')[1];
                const response = await fetch('/api/chat', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ audio: base64Audio, language: selectedLanguage })
                });

                if (myRequestId !== currentRequestId) return;

            if (response.status === 204) {
                if (isAwakeFrontend) {
                    // Stay in listening state
                    setOrbState(1, "Listening...", "Speak clearly about your animal...");
                } else {
                    setOrbState(0);
                }
                if (isAutoListening) {
                    setTimeout(() => startRecording(), 300);
                }
                return;
            }

            if (!response.ok) {
                throw new Error(`Server returned ${response.status}`);
            }

            const responseData = await response.json();

            if (responseData.wake_word_detected) {
                wakeUpAndStartConsultation(responseData.query_text);
                return;
            }

            stopActivePlayback();

            const fullText = responseData.reply_text || "";
            const queryText = responseData.query_text || "";

            if (isAwakeFrontend && queryText) {
                if (userMsgBox) userMsgBox.style.display = 'block';
                if (userMsgText) userMsgText.textContent = queryText;
            }

            const b64 = responseData.audio_base64 || "";
            const byteCharacters = b64 ? atob(b64) : "";
            const byteNumbers = new Array(byteCharacters.length);
            for (let i = 0; i < byteCharacters.length; i++) {
                byteNumbers[i] = byteCharacters.charCodeAt(i);
            }
            const byteArray = new Uint8Array(byteNumbers);
            const audioBlobResponse = new Blob([byteArray], {type: 'audio/mp3'});

            if (!isAwakeFrontend) {
                if (queryText) {
                    if (userMsgBox) userMsgBox.style.display = 'block';
                    if (userMsgText) userMsgText.textContent = queryText;
                }
                setOrbState(0);
                if (isAutoListening) setTimeout(() => startRecording(), 300);
                return;
            }

            setOrbState(3, "Dr. Gopu", "");
            if (agentMsgBox) agentMsgBox.style.display = 'block';
            if (agentMsgText) agentMsgText.textContent = "";

            if (byteArray.length > 0) {
                const audioUrl = URL.createObjectURL(audioBlobResponse);
                currentAudio = new Audio(audioUrl);

                currentAudio.play().then(() => {
                    let duration = currentAudio.duration * 1000;
                    if (!duration || isNaN(duration) || duration === Infinity) duration = fullText.length * 60;
                    const timePerChar = duration / fullText.length;
                    let charIndex = 0;

                    currentTypeWriter = setInterval(() => {
                        if (!currentAudio) { clearInterval(currentTypeWriter); currentTypeWriter = null; return; }
                        if (charIndex < fullText.length) {
                            if (agentMsgText) agentMsgText.textContent += fullText.charAt(charIndex);
                            charIndex++;
                        } else {
                            clearInterval(currentTypeWriter); currentTypeWriter = null;
                        }
                    }, timePerChar);

                    currentAudio.onended = () => {
                        stopActivePlayback();
                        if (agentMsgText) agentMsgText.textContent = fullText;
                        URL.revokeObjectURL(audioUrl);
                        setOrbState(1, "Listening...", "Your turn to speak...");
                        if (isAutoListening) {
                            setTimeout(() => startRecording(), 300);
                        }
                    };
                }).catch(() => {
                    stopActivePlayback();
                    if (agentMsgText) agentMsgText.textContent = fullText;
                    setTimeout(() => {
                        setOrbState(1, "Listening...", "Your turn to speak...");
                        if (isAutoListening) setTimeout(() => startRecording(), 300);
                    }, 1000);
                });
            } else {
                const simDuration = Math.max(2000, fullText.length * 60);
                let charIndex = 0;
                currentTypeWriter = setInterval(() => {
                    if (charIndex < fullText.length) {
                        if (agentMsgText) agentMsgText.textContent += fullText.charAt(charIndex);
                        charIndex++;
                    } else {
                        clearInterval(currentTypeWriter); currentTypeWriter = null;
                        setTimeout(() => {
                            setOrbState(1, "Listening...", "Your turn to speak...");
                            if (isAutoListening) setTimeout(() => startRecording(), 300);
                        }, 500);
                    }
                }, simDuration / Math.max(1, fullText.length));
            }

        } catch (error) {
            console.error("Error sending audio to backend:", error);
            if (isAwakeFrontend) {
                setOrbState(1, "Listening...", "Ready for your voice...");
            } else {
                setOrbState(0);
            }
            if (isAutoListening) setTimeout(() => startRecording(), 300);
        }
        }; // close reader.onloadend
    }

    // Language selection & Greet trigger
    const langBtns = document.querySelectorAll('.lang-btn');
    if (langBtns) {
        langBtns.forEach(btn => {
            btn.addEventListener('click', async (e) => {
                currentRequestId++;
                selectedLanguage = e.currentTarget.getAttribute('data-lang') || 'en';
                const langModal = document.getElementById('language-modal');
                if (langModal) langModal.style.display = 'none';

                const flagMap = { 'en': '🇬🇧', 'te': '🇮🇳', 'hi': '🇮🇳' };
                const textMap = { 'en': 'English', 'te': 'Telugu', 'hi': 'Hindi' };
                if (currentLangFlag) currentLangFlag.textContent = flagMap[selectedLanguage] || '🇬🇧';
                if (currentLangText) currentLangText.textContent = textMap[selectedLanguage] || 'English';

                isAwakeFrontend = true;
                isAutoListening = true;
                setOrbState(3, "Dr. Gopu", "Starting consultation...");

                try {
                    const greetResponse = await fetch('/api/greet', {
                        method: 'POST',
                        body: new URLSearchParams({ language: selectedLanguage })
                    });
                    let fullText = "Hello! I am Dr. Gopu. How can I help you with your animal today?";
                    let audioBlob = null;
                    if (greetResponse.ok) {
                        const responseData = await greetResponse.json();
                        fullText = responseData.reply_text || fullText;
                        
                        const byteCharacters = atob(responseData.audio_base64);
                        const byteNumbers = new Array(byteCharacters.length);
                        for (let i = 0; i < byteCharacters.length; i++) {
                            byteNumbers[i] = byteCharacters.charCodeAt(i);
                        }
                        const byteArray = new Uint8Array(byteNumbers);
                        audioBlob = new Blob([byteArray], {type: 'audio/mp3'});
                    }
                    if (agentMsgBox) agentMsgBox.style.display = 'block';
                    if (agentMsgText) agentMsgText.textContent = "";

                    if (audioBlob && audioBlob.size > 0) {
                        const audioUrl = URL.createObjectURL(audioBlob);
                        currentAudio = new Audio(audioUrl);
                        currentAudio.play().then(() => {
                            let duration = currentAudio.duration * 1000;
                            if (!duration || isNaN(duration) || duration === Infinity) duration = fullText.length * 60;
                            const timePerChar = duration / fullText.length;
                            let charIndex = 0;
                            currentTypeWriter = setInterval(() => {
                                if (!currentAudio) { clearInterval(currentTypeWriter); currentTypeWriter = null; return; }
                                if (charIndex < fullText.length) {
                                    if (agentMsgText) agentMsgText.textContent += fullText.charAt(charIndex);
                                    charIndex++;
                                } else {
                                    clearInterval(currentTypeWriter); currentTypeWriter = null;
                                }
                            }, timePerChar);

                            currentAudio.onended = () => {
                                stopActivePlayback();
                                if (agentMsgText) agentMsgText.textContent = fullText;
                                URL.revokeObjectURL(audioUrl);
                                setOrbState(1, "Listening...", "Speak about your animal's symptoms...");
                                if (isAutoListening) setTimeout(() => startRecording(), 300);
                            };
                        }).catch(() => {
                            stopActivePlayback();
                            if (agentMsgText) agentMsgText.textContent = fullText;
                            setOrbState(1);
                            if (isAutoListening) setTimeout(() => startRecording(), 300);
                        });
                    } else {
                        if (agentMsgText) agentMsgText.textContent = fullText;
                        setTimeout(() => {
                            setOrbState(1);
                            if (isAutoListening) setTimeout(() => startRecording(), 300);
                        }, 2000);
                    }
                } catch (err) {
                    console.error("Language select greet error:", err);
                    setOrbState(1);
                    if (isAutoListening) setTimeout(() => startRecording(), 300);
                }
            });
        });
    }

    // Trigger language modal from top pill
    if (langTriggerBtn) {
        langTriggerBtn.addEventListener('click', showLanguageModal);
    }

    // Mic / Connect button click & Interruption
    function triggerInterruptionOrToggle() {
        currentRequestId++;
        if (!isAwakeFrontend) {
            wakeUpAndStartConsultation();
        } else if (stateIndex === 3) {
            // Instant barge-in interruption while Dr. Gopu is speaking!
            stopActivePlayback();
            isAutoListening = true;
            setOrbState(1, "Listening...", "Interrupted! Speak your question...");
            startRecording();
        } else if (stateIndex === 1) {
            isAutoListening = false;
            stopRecording();
        } else {
            isAutoListening = true;
            startRecording();
        }
    }

    if (micBtn) {
        micBtn.addEventListener('click', triggerInterruptionOrToggle);
    }
    if (orb) {
        orb.style.cursor = 'pointer';
        orb.addEventListener('click', triggerInterruptionOrToggle);
    }
    document.addEventListener('keydown', (e) => {
        if (e.code === 'Space' && e.target.tagName !== 'INPUT' && e.target.tagName !== 'TEXTAREA') {
            e.preventDefault();
            triggerInterruptionOrToggle();
        }
    });

    function endCall() {
        isAutoListening = false;
        stopVolumeMonitor();
        stopActivePlayback();
        fetch('/api/endcall', { method: 'POST' }).catch(() => {});
        if (mediaRecorder && mediaRecorder.state !== 'inactive') {
            mediaRecorder.stop();
        }
        if (globalAudioStream) {
            globalAudioStream.getTracks().forEach(track => track.stop());
            globalAudioStream = null;
        }
        isAwakeFrontend = false;
        if (timerInterval) {
            clearInterval(timerInterval);
            timerInterval = null;
        }
        secondsElapsed = 0;
        if (callTimer) callTimer.textContent = "00:00:00";

        if (userMsgBox) userMsgBox.style.display = 'none';
        if (agentMsgBox) agentMsgBox.style.display = 'none';

        setOrbState(0);
        isAutoListening = true;
        setTimeout(() => startRecording(), 300);
    }

    if (closeBtn) closeBtn.addEventListener('click', endCall);
    if (topCloseBtn) topCloseBtn.addEventListener('click', endCall);

    // Initial Start
    setOrbState(0);
    fetch('/api/endcall', { method: 'POST' }).catch(() => {});
    isAutoListening = true;
    startRecording();
});
