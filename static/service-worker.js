self.addEventListener('push', event => {
    if (!event.data) return;
    const payload = event.data.json();
    event.waitUntil(self.registration.showNotification(payload.actor || 'Connect', {
        body: payload.kind || 'You have a new update.',
        data: {url: payload.url || '/'},
    }));
});

self.addEventListener('notificationclick', event => {
    event.notification.close();
    const destination = new URL(event.notification.data.url || '/', self.location.origin).href;
    event.waitUntil(clients.openWindow(destination));
});
