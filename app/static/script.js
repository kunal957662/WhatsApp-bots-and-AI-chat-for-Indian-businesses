
document.addEventListener("DOMContentLoaded", () => {

    const startButton = document.getElementById("start-recording");
    const questionBox = document.getElementById("question");
    const voiceStatus = document.getElementById("voice-status");

    if (!startButton || !questionBox || !voiceStatus) {
        console.error("Voice elements not found in HTML.");
        return;
    }

    const SpeechRecognition =
        window.SpeechRecognition ||
        window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
        startButton.disabled = true;
        voiceStatus.textContent =
            "Voice recognition is not supported in this browser. Please use Chrome.";
        return;
    }

    const recognition = new SpeechRecognition();

    recognition.lang = "en-IN";
    recognition.continuous = false;
    recognition.interimResults = true;

    let finalTranscript = "";

    startButton.addEventListener("click", () => {

        finalTranscript = "";

        startButton.disabled = true;
        startButton.textContent = "🎤 Listening...";
        voiceStatus.textContent = "Starting microphone...";

        try {
            recognition.start();
        } catch (error) {
            startButton.disabled = false;
            startButton.textContent = "🎤 Start Speaking";
            voiceStatus.textContent = "Could not start: " + error.message;
            console.error("Microphone startup error:", error);
        }
    });

    recognition.onstart = () => {
        voiceStatus.textContent = "Listening... Speak your question.";
    };

    recognition.onresult = (event) => {

        let interimTranscript = "";

        for (let i = event.resultIndex; i < event.results.length; i++) {

            const transcript = event.results[i][0].transcript;

            if (event.results[i].isFinal) {
                finalTranscript += transcript + " ";
            } else {
                interimTranscript += transcript;
            }
        }

        questionBox.value = finalTranscript + interimTranscript;
    };

    recognition.onend = () => {
        startButton.disabled = false;
        startButton.textContent = "🎤 Start Speaking";

        if (finalTranscript.trim()) {
            voiceStatus.textContent = "Speech converted successfully!";
        } else {
            voiceStatus.textContent = "No speech detected. Please try again.";
        }
    };

    recognition.onerror = (event) => {

        startButton.disabled = false;
        startButton.textContent = "🎤 Start Speaking";

        const messages = {
            "not-allowed": "Microphone permission denied. Allow microphone access in Chrome.",
            "service-not-allowed": "Speech recognition service is blocked.",
            "no-speech": "No speech detected. Please try again.",
            "audio-capture": "Microphone not found. Check your microphone.",
            "network": "Network error. Check your internet connection."
        };

        voiceStatus.textContent =
            messages[event.error] || "Voice error: " + event.error;

        console.error("Speech recognition error:", event.error);
    };

});
