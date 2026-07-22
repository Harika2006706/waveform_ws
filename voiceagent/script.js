document.addEventListener('DOMContentLoaded', () => {
    let ws;
    let mediaRecorder;
    let audioStream;
    let isAwakeFrontend = false;
    let stateIndex = 0; 
    let currentAudio = null;
    let currentTypeWriter = null;

    const orb = document.getElementById('anima-orb');
    const statusText = document.getElementById('status-text');
    const subtitleText = document.getElementById('subtitle-text');
    const micBtn = document.getElementById('mic-btn');
    const micBtnText = document.getElementById('mic-btn-text');
    const userMsgBox = document.getElementById('user-msg-box');
    const userMsgText = document.getElementById('user-msg-text');
    const agentMsgBox = document.getElementById('agent-msg-box');
    const agentMsgText = document.getElementById('agent-msg-text');
    const languageModal = document.getElementById('language-modal');
    const callTimer = document.getElementById('call-timer');
    
    let timerInterval = null;
    let secondsElapsed = 0;

    function startTimer() {
        if (timerInterval) return;
        secondsElapsed = 0;
        timerInterval = setInterval(() => {
            secondsElapsed++;
            const hrs = Math.floor(secondsElapsed / 3600);
            const mins = Math.floor((secondsElapsed % 3600) / 60);
            const secs = secondsElapsed % 60;
            callTimer.innerText = `${hrs.toString().padStart(2, '0')}:${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
        }, 1000);
    }

    // Language options
    document.querySelectorAll('.lang-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const lang = btn.dataset.lang;
            languageModal.style.display = 'none';
            isAwakeFrontend = true;
            setOrbState(1); // Listening
            
            // Connect to WebSocket now that we have a language
            initWebSocket(lang);
        });
    });

    function setOrbState(index, customHeader, customSub) {
        stateIndex = index;
        orb.className = 'orb';
        
        if (stateIndex === 0) { // Standby
            orb.classList.add('idle');
            if (statusText) statusText.innerText = customHeader || 'Standby';
            if (subtitleText) subtitleText.innerText = customSub || 'Say "Hey Gopu" or click Connect to start';
            if (micBtnText) micBtnText.innerText = "Connect Consultation";
        } 
        else if (stateIndex === 1) { // Listening
            orb.classList.add('listening');
            if (statusText) statusText.innerText = customHeader || 'Listening...';
            if (subtitleText) subtitleText.innerText = customSub || 'Speak clearly about your animal...';
            if (micBtnText) micBtnText.innerText = "Mute / Pause";
        } 
        else if (stateIndex === 2) { // Processing
            orb.classList.add('processing');
            if (statusText) statusText.innerText = customHeader || 'Processing...';
            if (subtitleText) subtitleText.innerText = customSub || 'Dr. Gopu is thinking...';
        } 
        else if (stateIndex === 3) { // Speaking
            orb.classList.add('speaking');
            if (statusText) statusText.innerText = customHeader || 'Dr. Gopu';
            if (subtitleText) subtitleText.innerText = customSub || 'Replying...';
        }
    }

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

    async function initWebSocket(initialLang = null) {
        if (!audioStream) {
            try {
                audioStream = await navigator.mediaDevices.getUserMedia({ audio: true });
            } catch (err) {
                console.error("Mic access denied", err);
                return;
            }
        }

        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const langQuery = initialLang ? `?lang=${initialLang}` : '?lang=en';
        ws = new WebSocket(`${protocol}//${window.location.host}/ws${langQuery}`);

        ws.onopen = async () => {
            console.log("WebSocket connected.");
            startTimer();
            mediaRecorder = new MediaRecorder(audioStream, { mimeType: 'audio/webm' });
            
            mediaRecorder.ondataavailable = (e) => {
                if (e.data.size > 0 && ws.readyState === WebSocket.OPEN) {
                    ws.send(e.data);
                }
            };
            
            // Send audio chunks every 250ms
            mediaRecorder.start(250); 
            setOrbState(0);
        };

        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);
            
            if (data.type === 'wake_word_detected') {
                document.getElementById('wake-chime')?.play().catch(e => {});
                languageModal.style.display = 'flex';
                
                if (userMsgBox && data.text) {
                    userMsgBox.style.display = 'block';
                    userMsgText.textContent = data.text;
                }
            }
            else if (data.type === 'transcript') {
                if (isAwakeFrontend) {
                    setOrbState(2); // Processing
                    if (userMsgBox) {
                        userMsgBox.style.display = 'block';
                        userMsgText.textContent = data.text;
                    }
                } else {
                    if (userMsgBox) {
                        userMsgBox.style.display = 'block';
                        userMsgText.textContent = data.text;
                    }
                }
            }
            else if (data.type === 'audio') {
                if (!isAwakeFrontend) return;
                
                stopActivePlayback();
                setOrbState(3); // Speaking
                
                if (agentMsgBox) {
                    agentMsgBox.style.display = 'block';
                    agentMsgText.textContent = "";
                }
                
                const b64 = data.audio;
                const byteCharacters = atob(b64);
                const byteNumbers = new Array(byteCharacters.length);
                for (let i = 0; i < byteCharacters.length; i++) {
                    byteNumbers[i] = byteCharacters.charCodeAt(i);
                }
                const byteArray = new Uint8Array(byteNumbers);
                const audioBlob = new Blob([byteArray], {type: 'audio/mp3'});
                
                const audioUrl = URL.createObjectURL(audioBlob);
                currentAudio = new Audio(audioUrl);
                
                currentAudio.play().then(() => {
                    // Typewriter effect
                    let duration = currentAudio.duration * 1000;
                    if (!duration || isNaN(duration)) duration = data.text.length * 60;
                    const timePerChar = duration / data.text.length;
                    let charIndex = 0;

                    currentTypeWriter = setInterval(() => {
                        if (!currentAudio) { clearInterval(currentTypeWriter); return; }
                        if (charIndex < data.text.length) {
                            if (agentMsgText) agentMsgText.textContent += data.text.charAt(charIndex);
                            charIndex++;
                        } else {
                            clearInterval(currentTypeWriter);
                        }
                    }, timePerChar);

                    currentAudio.onended = () => {
                        stopActivePlayback();
                        if (agentMsgText) agentMsgText.textContent = data.text;
                        
                        if (data.is_sleep) {
                            isAwakeFrontend = false;
                            setOrbState(0); // Standby
                        } else {
                            setOrbState(1); // Back to listening
                        }
                    };
                }).catch(console.error);
            }
        };

        ws.onclose = () => {
            console.log("WebSocket disconnected. Reconnecting...");
            setTimeout(initWebSocket, 2000);
        };
    }

    // Connect button click
    micBtn.addEventListener('click', async () => {
        if (stateIndex === 0) {
            document.getElementById('wake-chime')?.play().catch(e => {});
            
            // Ask for mic permission FIRST upon clicking
            try {
                if (!audioStream) {
                    audioStream = await navigator.mediaDevices.getUserMedia({ audio: true });
                }
                languageModal.style.display = 'flex';
            } catch (err) {
                alert("Microphone permission is required to start the consultation.");
            }
            
        } else if (stateIndex === 3) {
            // Interrupt
            stopActivePlayback();
            setOrbState(1, "Listening...", "Interrupted! Speak your question...");
        }
    });

});
