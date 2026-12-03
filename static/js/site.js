function csrfToken() {
    const cookie = document.cookie
        .split(';')
        .map(value => value.trim())
        .find(value => value.startsWith('csrftoken='));
    return cookie ? decodeURIComponent(cookie.slice('csrftoken='.length)) : '';
}

document.addEventListener('DOMContentLoaded', () => {
    const announcement = document.getElementById('live-announcement');
    const applyTheme = theme => {
        const isDark = theme === 'dark';
        document.documentElement.dataset.theme = isDark ? 'dark' : 'light';
        const themeColor = document.querySelector('meta[name="theme-color"]');
        if (themeColor) {
            themeColor.content = isDark ? '#11141c' : '#f5f7fb';
        }
        document.querySelectorAll('[data-theme-toggle]').forEach(button => {
            button.setAttribute('aria-pressed', String(isDark));
            button.setAttribute(
                'aria-label',
                isDark ? 'Switch to light theme' : 'Switch to dark theme',
            );
            const icon = button.querySelector('i');
            if (icon) {
                icon.className = `bi ${isDark ? 'bi-sun' : 'bi-moon-stars'}`;
            }
        });
    };
    applyTheme(document.documentElement.dataset.theme);
    document.querySelectorAll('[data-theme-toggle]').forEach(button => {
        button.addEventListener('click', () => {
            const theme = document.documentElement.dataset.theme === 'dark'
                ? 'light'
                : 'dark';
            try {
                localStorage.setItem('connect-theme', theme);
            } catch {
                if (announcement) {
                    announcement.textContent = 'Theme changed for this page only.';
                }
            }
            applyTheme(theme);
        });
    });

    const showAvatarFallback = image => {
        const fallback = document.createElement('span');
        fallback.className = image.dataset.imageFallback || 'avatar-fallback';
        fallback.textContent = image.dataset.fallbackText || '?';
        image.replaceWith(fallback);
    };
    document.querySelectorAll('img[data-image-fallback]').forEach(image => {
        image.addEventListener('error', () => showAvatarFallback(image), {once: true});
        if (image.complete && !image.naturalWidth) {
            showAvatarFallback(image);
        }
    });
    document.querySelectorAll('img[data-media-fallback]').forEach(image => {
        const showMissingMedia = () => {
            const fallback = document.createElement('div');
            fallback.className = 'media-unavailable';
            fallback.setAttribute('role', 'img');
            fallback.textContent = 'This image is unavailable. The uploaded file may be missing.';
            image.replaceWith(fallback);
        };
        image.addEventListener('error', showMissingMedia, {once: true});
        if (image.complete && !image.naturalWidth) {
            showMissingMedia();
        }
    });

    document.querySelectorAll('.save-post-btn, .repost-btn').forEach(button => {
        button.addEventListener('click', async () => {
            button.disabled = true;
            try {
                const response = await fetch(button.dataset.actionUrl, {
                    method: 'POST',
                    headers: {'X-CSRFToken': csrfToken()},
                });
                const data = await response.json();
                if (!response.ok) {
                    throw new Error(data.error || 'Could not update this post.');
                }
                const isSave = button.classList.contains('save-post-btn');
                const active = isSave ? data.saved : data.reposted;
                button.setAttribute('aria-pressed', String(active));
                const label = button.querySelector('span');
                if (label) {
                    label.textContent = isSave
                        ? (active ? 'Saved' : 'Save')
                        : (active ? 'Reposted' : 'Repost');
                }
                const icon = button.querySelector('i');
                if (icon && isSave) {
                    icon.className = `bi ${active ? 'bi-bookmark-fill' : 'bi-bookmark'}`;
                }
                if (!isSave) {
                    document.querySelectorAll(
                        `[data-reposts-count="${button.dataset.postId}"]`,
                    ).forEach(count => {
                        count.textContent = `${data.reposts_count} Repost${data.reposts_count === 1 ? '' : 's'}`;
                    });
                    document.querySelectorAll(
                        `.repost-btn[data-post-id="${button.dataset.postId}"]`,
                    ).forEach(repostButton => {
                        repostButton.setAttribute('aria-pressed', String(active));
                        const text = repostButton.querySelector('span');
                        if (text) {
                            text.textContent = active ? 'Reposted' : 'Repost';
                        }
                    });
                }
            } catch (error) {
                if (announcement) {
                    announcement.textContent = error.message;
                }
            } finally {
                button.disabled = false;
            }
        });
    });

    const notificationSocket = document.body.dataset.notificationsSocket;
    if (notificationSocket) {
        const socket = new WebSocket(notificationSocket);
        socket.addEventListener('message', event => {
            const notification = JSON.parse(event.data);
            const badge = document.getElementById('notification-count');
            if (badge) {
                badge.hidden = false;
                badge.textContent = String(Number(badge.textContent || 0) + 1);
            }
            if (notification.kind === 'sent you a message') {
                const messageBadge = document.getElementById('message-count');
                if (messageBadge) {
                    messageBadge.hidden = false;
                    messageBadge.textContent = String(Number(messageBadge.textContent || 0) + 1);
                }
            }
            if (announcement) {
                announcement.textContent = `${notification.actor} ${notification.kind}`;
            }
        });
    }

    document.querySelectorAll('.like-btn, .unlike-btn').forEach(button => {
        button.addEventListener('click', async () => {
            const postId = button.dataset.postId;
            const isUnlike = button.classList.contains('unlike-btn');
            const response = await fetch(
                `/${isUnlike ? 'unlike' : 'like'}/${postId}/`,
                {
                    method: 'POST',
                    headers: {'X-CSRFToken': csrfToken()},
                },
            );
            if (!response.ok) {
                return;
            }
            const data = await response.json();
            document.querySelectorAll(`[data-likes-count="${postId}"]`).forEach(count => {
                count.textContent = `${data.likes_count} Like${data.likes_count === 1 ? '' : 's'}`;
            });
        });
    });
});
