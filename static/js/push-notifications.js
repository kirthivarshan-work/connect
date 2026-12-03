function base64UrlToBytes(base64Url) {
    const padding = '='.repeat((4 - base64Url.length % 4) % 4);
    const base64 = (base64Url + padding).replace(/-/g, '+').replace(/_/g, '/');
    return Uint8Array.from(atob(base64), character => character.charCodeAt(0));
}

document.addEventListener('DOMContentLoaded', () => {
    const button = document.querySelector('[data-push-toggle]');
    if (!button) return;

    const status = document.getElementById('push-status');
    const vapidKey = button.dataset.vapidKey;
    if (!('serviceWorker' in navigator) || !('PushManager' in window)) {
        button.disabled = true;
        status.textContent = 'This browser does not support push notifications.';
        return;
    }
    if (!vapidKey) {
        button.disabled = true;
        status.textContent = 'Push is unavailable until the server is configured with VAPID keys.';
        return;
    }

    let registrationPromise;
    const updateButton = async () => {
        registrationPromise = navigator.serviceWorker.register('/static/service-worker.js?v=2');
        const registration = await registrationPromise;
        if (await registration.pushManager.getSubscription()) {
            button.textContent = 'Disable browser notifications';
            status.textContent = 'Browser notifications are on.';
        }
    };
    updateButton().catch(error => {
        status.textContent = error.message;
    });

    button.addEventListener('click', async () => {
        button.disabled = true;
        status.textContent = 'Setting up notifications...';
        try {
            const registration = await registrationPromise;
            let subscription = await registration.pushManager.getSubscription();
            if (subscription) {
                const response = await fetch(button.dataset.unsubscribeUrl, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrfToken()},
                    body: JSON.stringify({endpoint: subscription.endpoint}),
                });
                if (!response.ok) throw new Error('Could not disable push notifications.');
                await subscription.unsubscribe();
                button.textContent = 'Enable browser notifications';
                status.textContent = 'Browser notifications are off.';
                return;
            }

            const permission = await Notification.requestPermission();
            if (permission !== 'granted') throw new Error('Notification permission was not granted.');
            subscription = await registration.pushManager.subscribe({
                userVisibleOnly: true,
                applicationServerKey: base64UrlToBytes(vapidKey),
            });
            const response = await fetch(button.dataset.subscribeUrl, {
                method: 'POST',
                headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrfToken()},
                body: JSON.stringify({subscription}),
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'Could not save your notification settings.');
            button.textContent = 'Disable browser notifications';
            status.textContent = 'Browser notifications are on.';
        } catch (error) {
            status.textContent = error.message;
        } finally {
            button.disabled = false;
        }
    });
});
