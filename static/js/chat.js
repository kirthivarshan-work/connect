function messageCsrfToken() {
    const input = document.querySelector('#chat-form [name=csrfmiddlewaretoken]');
    return input ? input.value : '';
}

document.addEventListener('DOMContentLoaded', () => {
    const chat = document.querySelector('[data-chat]');
    if (!chat) return;
    const messages = document.getElementById('chat-messages');
    const form = document.getElementById('chat-form');
    const error = document.getElementById('chat-error');

    const appendMessage = message => {
        if (document.querySelector(`[data-message-id="${message.id}"]`)) return;
        document.getElementById('chat-empty')?.remove();
        const bubble = document.createElement('div');
        bubble.className = `chat-bubble${message.is_mine ? ' mine' : ''}`;
        bubble.dataset.messageId = message.id;
        bubble.append(document.createTextNode(message.content));
        const time = document.createElement('time');
        time.textContent = new Date(message.created_at).toLocaleTimeString([], {
            hour: '2-digit',
            minute: '2-digit',
        });
        bubble.append(time);
        messages.append(bubble);
        messages.scrollTop = messages.scrollHeight;
    };

    const socket = new WebSocket(chat.dataset.socketUrl);
    socket.addEventListener('message', event => appendMessage(JSON.parse(event.data)));
    socket.addEventListener('close', () => {
        error.hidden = false;
        error.textContent = 'Live updates disconnected. You can still send messages; refresh to reconnect.';
    });

    messages.scrollTop = messages.scrollHeight;
    form.addEventListener('submit', async event => {
        event.preventDefault();
        const input = form.elements.content;
        const content = input.value.trim();
        if (!content) return;
        const response = await fetch(chat.dataset.sendUrl, {
            method: 'POST',
            headers: {
                'X-CSRFToken': messageCsrfToken(),
                'Content-Type': 'application/x-www-form-urlencoded',
            },
            body: new URLSearchParams({content}),
        });
        const data = await response.json();
        if (!response.ok) {
            error.hidden = false;
            error.textContent = data.error || 'Message could not be sent.';
            return;
        }
        error.hidden = true;
        input.value = '';
        if (socket.readyState !== WebSocket.OPEN) appendMessage(data.message);
    });
});
