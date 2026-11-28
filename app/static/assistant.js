
document.addEventListener("DOMContentLoaded", () => {
    if (document.getElementById("vyohm-ai-assistant")) return;

    const style = document.createElement("style");
    style.textContent = `
        #vyohm-ai-assistant {
            position: fixed;
            right: 24px;
            bottom: 24px;
            z-index: 99999;
            font-family: Arial, sans-serif;
        }

        #ai-assistant-button {
            width: 60px;
            height: 60px;
            border: none;
            border-radius: 50%;
            background: #123f40;
            color: white;
            font-size: 25px;
            cursor: grab;
            box-shadow: 0 4px 15px #0003;
            touch-action: none;
        }

        #ai-assistant-panel {
            display: none;
            position: absolute;
            right: 0;
            bottom: 75px;
            width: 340px;
            max-width: calc(100vw - 32px);
            height: 440px;
            max-height: 70vh;
            background: white;
            border: 1px solid #ddd;
            border-radius: 14px;
            overflow: hidden;
            box-shadow: 0 8px 30px #0003;
            flex-direction: column;
        }

        #ai-assistant-header {
            background: #123f40;
            color: white;
            padding: 15px;
            font-weight: bold;
            display: flex;
            justify-content: space-between;
        }

        #ai-assistant-close {
            background: none;
            color: white;
            border: none;
            font-size: 20px;
            cursor: pointer;
        }

        #ai-assistant-messages {
            flex: 1;
            padding: 12px;
            overflow-y: auto;
            font-size: 14px;
        }

        .ai-chat-message {
            padding: 10px 12px;
            margin: 8px 0;
            border-radius: 10px;
            max-width: 85%;
            line-height: 1.5;
            overflow-wrap: anywhere;
        }

        .ai-chat-user {
            background: #e4eeee;
            margin-left: auto;
        }

        .ai-chat-bot {
            background: #f1f1f1;
            margin-right: auto;
        }

        #ai-assistant-form {
            display: flex;
            padding: 10px;
            gap: 7px;
            border-top: 1px solid #ddd;
        }

        #ai-assistant-input {
            flex: 1;
            min-width: 0;
            padding: 11px;
            border: 1px solid #ccc;
            border-radius: 8px;
        }

        #ai-assistant-send {
            background: #123f40;
            color: white;
            border: none;
            padding: 0 15px;
            border-radius: 8px;
            cursor: pointer;
        }

        @media (max-width: 480px) {
            #vyohm-ai-assistant {
                right: 14px;
                bottom: 14px;
            }
        }
    `;
    document.head.appendChild(style);

    const widget = document.createElement("div");
    widget.id = "vyohm-ai-assistant";

    widget.innerHTML = `
        <section id="ai-assistant-panel">
            <header id="ai-assistant-header">
                <span>AI Atlas Assistant</span>
                <button id="ai-assistant-close" aria-label="Close chat">×</button>
            </header>

            <div id="ai-assistant-messages">
                <div class="ai-chat-message ai-chat-bot">
                    Hello! I'm your AI assistant. How can I help you?
                </div>
            </div>

            <form id="ai-assistant-form">
                <input
                    id="ai-assistant-input"
                    type="text"
                    placeholder="Ask your question..."
                    autocomplete="off"
                    required
                >
                <button id="ai-assistant-send" type="submit">Send</button>
            </form>
        </section>

        <button id="ai-assistant-button" aria-label="Open AI assistant">
            AI
        </button>
    `;

    document.body.appendChild(widget);

    const button = document.getElementById("ai-assistant-button");
    const panel = document.getElementById("ai-assistant-panel");
    const close = document.getElementById("ai-assistant-close");
    const form = document.getElementById("ai-assistant-form");
    const input = document.getElementById("ai-assistant-input");
    const messages = document.getElementById("ai-assistant-messages");

    button.addEventListener("click", () => {
        if (button.dataset.dragged === "true") {
            button.dataset.dragged = "false";
            return;
        }

        panel.style.display =
            panel.style.display === "flex" ? "none" : "flex";

        if (panel.style.display === "flex") input.focus();
    });

    close.addEventListener("click", () => {
        panel.style.display = "none";
    });

    // Make the assistant button movable
    let startX = 0;
    let startY = 0;
    let startLeft = 0;
    let startTop = 0;
    let dragging = false;

    button.addEventListener("pointerdown", (event) => {
        startX = event.clientX;
        startY = event.clientY;

        const rect = widget.getBoundingClientRect();
        startLeft = rect.left;
        startTop = rect.top;

        dragging = true;
        button.dataset.dragged = "false";
        button.setPointerCapture(event.pointerId);
    });

    button.addEventListener("pointermove", (event) => {
        if (!dragging) return;

        const dx = event.clientX - startX;
        const dy = event.clientY - startY;

        if (Math.abs(dx) > 5 || Math.abs(dy) > 5) {
            button.dataset.dragged = "true";
        }

        if (button.dataset.dragged === "true") {
            const left = Math.max(
                0,
                Math.min(window.innerWidth - 65, startLeft + dx)
            );

            const top = Math.max(
                0,
                Math.min(window.innerHeight - 65, startTop + dy)
            );

            widget.style.left = `${left}px`;
            widget.style.top = `${top}px`;
            widget.style.right = "auto";
            widget.style.bottom = "auto";

            panel.style.right = "0";
            panel.style.left = "auto";
            panel.style.bottom = "75px";
            panel.style.top = "auto";
        }
    });

    button.addEventListener("pointerup", () => {
        dragging = false;
    });

    button.addEventListener("pointercancel", () => {
        dragging = false;
    });

    function addMessage(text, sender) {
        const message = document.createElement("div");
        message.className =
            `ai-chat-message ${sender === "user" ? "ai-chat-user" : "ai-chat-bot"}`;
        message.textContent = text;
        messages.appendChild(message);
        messages.scrollTop = messages.scrollHeight;
        return message;
    }

    // Backend connection will be added in the next step
    form.addEventListener("submit", async (event) => {
        event.preventDefault();

        const question = input.value.trim();
        if (!question) return;

        addMessage(question, "user");
        input.value = "";

        const reply = addMessage("Thinking...", "bot");

        try {
            const response = await fetch("/assistant/chat", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ message: question })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.detail || "Assistant request failed.");
            }

            reply.textContent = data.reply || "I couldn't generate a response.";
        } catch (error) {
            reply.textContent = "Sorry, the assistant is temporarily unavailable.";
            console.error(error);
        }
    });
});
