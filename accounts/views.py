import logging
from smtplib import SMTPException

from django.contrib import messages
from django.conf import settings
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.utils import timezone
from posts.models import Post
from .models import User
from .forms import RegisterForm
from .forms import ProfileUpdateForm
from django.db.models import Q

from interactions.forms import CommentForm
from interactions.models import Follow, Repost

logger = logging.getLogger(__name__)
is_following = False


def _visible_post_filter(user, relation_prefix=''):
    author_path = f'{relation_prefix}author'
    visibility = Q(**{f'{author_path}__is_private': False})
    if user.is_authenticated:
        visibility |= Q(**{author_path: user})
        visibility |= Q(**{
            f'{author_path}__followers__follower': user,
            f'{author_path}__followers__is_approved': True,
        })
    return visibility


def register_view(request):

    if request.method == 'POST':

        form = RegisterForm(request.POST)

        if form.is_valid():
            user = form.save(commit=False)
            user.terms_accepted_at = timezone.now()
            user.save()
            try:
                send_mail(
                    'Welcome to Connect',
                    f'Hi {user.username}, your Connect account is ready. '
                    'You can now sign in and join your campus community.',
                    settings.DEFAULT_FROM_EMAIL,
                    [user.email],
                    fail_silently=False,
                )
            except (SMTPException, OSError):
                logger.exception('Welcome email could not be sent for user %s', user.pk)
                messages.warning(
                    request,
                    'Your account was created, but the welcome email could not be sent. '
                    'Check the email server settings and try again later.',
                )
            else:
                messages.success(request, 'Your account is ready. Welcome to Connect!')
            return redirect('login')

    else:
        form = RegisterForm()

    return render(
        request,
        'accounts/register.html',
        {'form': form}
    )


def legal_page(request, page):
    legal_pages = {
        'terms': {
            'title': 'Terms of Service',
            'sections': [
                ('Using Connect', 'Use Connect respectfully and lawfully. Do not impersonate others, harass people, upload harmful material, or attempt to disrupt the service.'),
                ('Your content', 'You retain ownership of content you upload. You give Connect permission to store and display it as needed to provide the service and to the audience you choose through your account and privacy settings.'),
                ('Visibility and safety', 'Public posts may be visible to other users. Private-account controls limit access within the app but do not replace careful sharing. You are responsible for your account credentials and activity.'),
                ('Availability and changes', 'The service is provided as-is for this project and may change or become unavailable. We may remove content or restrict accounts that violate these terms.'),
                ('Contact', 'For questions about these terms, contact the application administrator using the support address configured for this deployment.'),
            ],
        },
        'privacy': {
            'title': 'Privacy Policy',
            'sections': [
                ('Information stored', 'Connect stores account details such as username, email address, region and country, profile information, posts, messages, follows, and notification data that you provide or create while using the app.'),
                ('How information is used', 'Information is used to operate accounts, display social features, deliver notifications, protect the service, and respond to support requests. Email is used for account-related messages such as welcome and password-reset emails.'),
                ('Sharing and visibility', 'Your profile and content may be visible according to your account privacy settings. Messages are visible to their conversation participants. The app does not intentionally sell personal information.'),
                ('Retention and controls', 'Information remains in the application database and uploaded-media storage until deleted by you or the administrator, subject to backups and operational requirements. Contact the administrator to request account or data removal.'),
                ('Security and contact', 'The operator should protect credentials, configure HTTPS and secure backups, and limit access to stored data. For privacy questions or requests, contact the application administrator.'),
            ],
        },
        'copyright': {
            'title': 'Copyright',
            'sections': [
                ('Application materials', 'Connect application code, branding, and original interface materials are protected by applicable copyright laws. All rights not expressly granted are reserved by their respective owners.'),
                ('User uploads', 'Users retain responsibility for the images, videos, text, and other materials they upload. Upload only material you own or are permitted to share.'),
                ('Copyright concerns', 'If you believe content hosted by this deployment infringes your rights, contact the application administrator with the content location and an explanation of your claim so it can be reviewed.'),
            ],
        },
    }
    content = legal_pages.get(page)
    if content is None:
        return redirect('feed')
    return render(request, 'accounts/legal.html', content)


from django.contrib.auth.decorators import login_required


@login_required
def profile_view(request):
    posts = Post.objects.filter(author=request.user).order_by('-created_at')
    posts_count=posts.count()
    followers_count=Follow.objects.filter(
        following=request.user,
        is_approved=True,
    ).count()
    following_count=Follow.objects.filter(
        follower=request.user,
        is_approved=True,
    ).count()

    visible_posts = _visible_post_filter(request.user)
    reposts = Repost.objects.filter(
        user=request.user,
    ).filter(
        _visible_post_filter(request.user, 'post__'),
    ).exclude(
        post__author=request.user,
    ).distinct().select_related(
        'post__author',
        'user',
    ).prefetch_related(
        'post__likes',
        'post__comments',
        'post__comments__user',
        'post__reposts',
    )
    saved_posts = Post.objects.filter(
        saved_by__user=request.user,
    ).filter(
        visible_posts,
    ).exclude(
        pk__in=posts.values_list('pk', flat=True),
    ).exclude(
        pk__in=reposts.values_list('post_id', flat=True),
    ).distinct().select_related(
        'author',
    ).prefetch_related(
        'likes',
        'comments',
        'comments__user',
        'reposts',
    ).order_by(
        '-saved_by__created_at',
    )
    return render(request,'accounts/profile.html',{
        'posts': posts,
        'posts_count': posts_count,
        'followers_count': followers_count,
        'following_count': following_count,
        'reposts': reposts,
        'saved_posts': saved_posts,
        'comment_form': CommentForm(),
        'saved_post_ids': set(
            request.user.saved_posts.values_list('post_id', flat=True)
        ),
        'reposted_post_ids': set(
            request.user.reposts.values_list('post_id', flat=True)
        ),
    })

@login_required
def edit_profile(request):

    if request.method == 'POST':

        form = ProfileUpdateForm(
            request.POST,
            request.FILES,
            instance=request.user
        )

        if form.is_valid():
            form.save()
            return redirect('profile')

    else:

        form = ProfileUpdateForm(
            instance=request.user
        )

    return render(
        request,
        'accounts/edit_profile.html',
        {'form': form}
    )


@login_required
def account_settings(request):
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            return redirect('account_settings')
    else:
        form = ProfileUpdateForm(instance=request.user)

    pending_requests = Follow.objects.filter(
        following=request.user,
        is_approved=False,
    ).select_related('follower')
    return render(request, 'accounts/settings.html', {
        'form': form,
        'pending_requests': pending_requests,
        'vapid_public_key': settings.VAPID_PUBLIC_KEY,
    })


@login_required
def saved_posts(request):
    posts = Post.objects.filter(
        saved_by__user=request.user,
    ).filter(
        _visible_post_filter(request.user),
    ).distinct().select_related(
        'author',
    ).prefetch_related(
        'likes',
        'comments',
        'comments__user',
        'reposts',
    ).order_by(
        '-saved_by__created_at',
    )
    return render(request, 'accounts/saved_posts.html', {
        'posts': posts,
        'comment_form': CommentForm(),
        'saved_post_ids': set(
            request.user.saved_posts.values_list('post_id', flat=True)
        ),
        'reposted_post_ids': set(
            request.user.reposts.values_list('post_id', flat=True)
        ),
    })



def user_profile(request, username):

    profile_user=get_object_or_404(User,username=username)
    posts=Post.objects.filter(author=profile_user).order_by('-created_at')
    posts_count=posts.count()
    followers_count=Follow.objects.filter(
        following=profile_user,
        is_approved=True,
    ).count()
    following_count=Follow.objects.filter(
        follower=profile_user,
        is_approved=True,
    ).count()
    is_following=False
    follow_pending=False
    if request.user.is_authenticated:
        is_following=Follow.objects.filter(
            follower=request.user,
            following=profile_user
        ).exists()
        follow_pending=Follow.objects.filter(
            follower=request.user,
            following=profile_user,
            is_approved=False,
        ).exists()
    can_view_posts = (
        not profile_user.is_private
        or request.user == profile_user
        or is_following and not follow_pending
    )
    reposts = Repost.objects.filter(
        user=profile_user,
    ).filter(
        _visible_post_filter(request.user, 'post__'),
    ).exclude(
        post__author=profile_user,
    ).distinct().select_related(
        'post__author',
        'user',
    ).prefetch_related(
        'post__likes',
        'post__comments',
        'post__comments__user',
        'post__reposts',
    )
    saved_posts = []
    is_own_profile = (
        request.user.is_authenticated
        and request.user.pk == profile_user.pk
    )
    if is_own_profile:
        saved_posts = Post.objects.filter(
            saved_by__user=profile_user,
        ).filter(
            _visible_post_filter(profile_user),
        ).exclude(
            pk__in=posts.values_list('pk', flat=True),
        ).exclude(
            pk__in=reposts.values_list('post_id', flat=True),
        ).distinct().select_related(
            'author',
        ).prefetch_related(
            'likes',
            'comments',
            'comments__user',
            'reposts',
        ).order_by(
            '-saved_by__created_at',
        )

    return render(request,'accounts/user_profile.html',{
        'profile_user': profile_user,
        'posts': posts if can_view_posts else [],
        'posts_count': posts_count if can_view_posts else None,
        'followers_count': followers_count,
        'following_count': following_count,
        'is_following': is_following and not follow_pending,
        'follow_pending': follow_pending,
        'can_view_posts': can_view_posts,
        'reposts': reposts if can_view_posts else [],
        'saved_posts': saved_posts,
        'is_own_profile': is_own_profile,
        'comment_form': CommentForm(),
        'saved_post_ids': (
            set(request.user.saved_posts.values_list('post_id', flat=True))
            if request.user.is_authenticated else set()
        ),
        'reposted_post_ids': (
            set(request.user.reposts.values_list('post_id', flat=True))
            if request.user.is_authenticated else set()
        ),
    })

@login_required
def search_users(request):

    query = request.GET.get('q', '').strip()

    users=[]

    if query:
        users=User.objects.filter(
            Q(username__icontains=query) |
            Q(first_name__icontains=query) |
            Q(last_name__icontains=query) |
                Q(email__icontains=query)
        )

    return render(request,'accounts/search.html',{
        'users': users,
        'query': query
    })
def followers_list(request,username):
    profile_user=get_object_or_404(User,username=username)
    followers=Follow.objects.filter(
        following=profile_user,
        is_approved=True,
    )

    return render(request,'accounts/followers.html',{
        'profile_user':profile_user,
        'followers':followers
    })
def following_list(request,username):
    profile_user=get_object_or_404(User,username=username)
    following=Follow.objects.filter(
        follower=profile_user,
        is_approved=True,
    )

    return render(request,'accounts/following.html',{
        'profile_user':profile_user,
        'following':following
    })