
document.addEventListener("DOMContentLoaded", () => {
    const startButton = document.getElementById("start-recording");
    const questionBox = document.getElementById("question");
    const voiceStatus = document.getElementById("voice-status");

    if (!startButton || !questionBox || !voiceStatus) {
        console.error("Voice recognition elements not found.");
        return;
    }

    const SpeechRecognition =
        window.SpeechRecognition ||
        window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
        startButton.disabled = true;
        voiceStatus.textContent =
            "Voice recognition is not supported. Please use Google Chrome.";
        return;
    }

    const recognition = new SpeechRecognition();

    recognition.lang = "en-IN";
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;

    let finalTranscript = "";
    let isListening = false;

    startButton.addEventListener("click", () => {
        if (isListening) return;

        finalTranscript = questionBox.value.trim();

        if (finalTranscript) {
            finalTranscript += " ";
        }

        startButton.disabled = true;
        startButton.textContent = "🎤 Listening...";
        voiceStatus.textContent = "Requesting microphone access...";

        try {
            recognition.start();
        } catch (error) {
            resetButton();
            voiceStatus.textContent =
                "Unable to start recording. Please try again.";
            console.error("Recognition start error:", error);
        }
    });

    recognition.onstart = () => {
        isListening = true;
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

    recognition.onerror = (event) => {
        const messages = {
            "not-allowed":
                "Microphone permission denied. Allow microphone access in Chrome.",
            "service-not-allowed":
                "Speech recognition service is blocked.",
            "no-speech":
                "No speech detected. Please try again.",
            "audio-capture":
                "Microphone not found. Check your microphone.",
            "network":
                "Network error. Check your internet connection.",
            "aborted":
                "Recording was stopped."
        };

        voiceStatus.textContent =
            messages[event.error] || "Voice recognition error: " + event.error;

        console.error("Speech recognition error:", event.error);
    };

    recognition.onend = () => {
        isListening = false;
        resetButton();

        if (finalTranscript.trim()) {
            voiceStatus.textContent =
                "Speech converted successfully!";
        } else if (!voiceStatus.textContent.includes("permission denied") &&
                   !voiceStatus.textContent.includes("not found") &&
                   !voiceStatus.textContent.includes("Network error")) {
            voiceStatus.textContent =
                "Recording finished. No speech detected. Please try again.";
        }
    };

    function resetButton() {
        isListening = false;
        startButton.disabled = false;
        startButton.textContent = "🎤 Start Speaking";
    }
});
