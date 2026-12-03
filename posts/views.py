from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db.models import Q
from interactions.models import Follow
from .models import Post
from .forms import PostForm
from interactions.forms import CommentForm
from stories.models import Story
from django.utils import timezone
from datetime import timedelta
from interactions.models import Repost

@login_required
def create_post(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            return redirect('feed')
    else:
        form = PostForm()

    return render(
        request,
        'posts/create_post.html',
        {'form': form}
    )


@login_required
def edit_post(request, pk):
    post = get_object_or_404(Post, pk=pk, author=request.user)
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            form.save()
            return redirect('post_detail', pk=post.pk)
    else:
        form = PostForm(instance=post)
    return render(request, 'posts/edit_post.html', {
        'form': form,
        'post': post,
    })


@login_required
@require_POST
def delete_post(request, pk):
    post = get_object_or_404(Post, pk=pk, author=request.user)
    post.delete()
    return redirect('profile')

@login_required
def feed(request):
    following_ids = Follow.objects.filter(
        follower=request.user,
        is_approved=True,
    ).values_list(
        'following_id',
        flat=True
    )
    posts = Post.objects.filter(
        Q(author=request.user) |
        Q(author__id__in=following_ids)
    ).select_related(
        'author'
    ).prefetch_related(
        'likes',
        'comments',
        'comments__user',
        'reposts',
    )
    feed_items_by_post = {
        post.pk: {
            'post': post,
            'reposted_by': None,
            'created_at': post.created_at,
        }
        for post in posts
    }
    visible_post_authors = (
        Q(post__author=request.user)
        | Q(post__author__is_private=False)
        | Q(
            post__author__followers__follower=request.user,
            post__author__followers__is_approved=True,
        )
    )
    reposts = Repost.objects.filter(
        user_id__in=[request.user.pk, *following_ids],
    ).filter(
        visible_post_authors,
    ).exclude(
        post__author=request.user,
    ).select_related(
        'post__author',
        'user',
    ).prefetch_related(
        'post__likes',
        'post__comments',
        'post__comments__user',
        'post__reposts',
    )
    for repost in reposts:
        current_item = feed_items_by_post.get(repost.post_id)
        if current_item is None or repost.created_at > current_item['created_at']:
            feed_items_by_post[repost.post_id] = {
                'post': repost.post,
                'reposted_by': repost.user,
                'created_at': repost.created_at,
            }
    feed_items = list(feed_items_by_post.values())
    feed_items.sort(key=lambda item: item['created_at'], reverse=True)
    comment_form = CommentForm()
    context = {
        'feed_items': feed_items,
        'comment_form': comment_form,
        'saved_post_ids': set(
            request.user.saved_posts.values_list('post_id', flat=True)
        ),
        'reposted_post_ids': set(
            request.user.reposts.values_list('post_id', flat=True)
        ),
        'stories': Story.objects.filter(
            created_at__gte=timezone.now() - timedelta(hours=24)
        ).filter(
            Q(user=request.user) | Q(user__in=following_ids)
        ).select_related('user').order_by('-created_at'),
    }
    return render(
        request,
        'posts/feed.html',
        context
    )

@login_required
def post_detail(request,pk):
    visible_posts = Post.objects.filter(
        Q(author=request.user)
        | Q(author__is_private=False)
        | Q(
            author__followers__follower=request.user,
            author__followers__is_approved=True,
        )
    ).distinct()
    post=get_object_or_404(visible_posts, id=pk)
    comment_form=CommentForm()

    return render(request,'posts/post_detail.html',{
        'post':post,
        'comment_form':comment_form,
        'saved_post_ids': (
            set(request.user.saved_posts.values_list('post_id', flat=True))
            if request.user.is_authenticated else set()
        ),
        'reposted_post_ids': (
            set(request.user.reposts.values_list('post_id', flat=True))
            if request.user.is_authenticated else set()
        ),
    })