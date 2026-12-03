from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from interactions.models import Follow

from .forms import StoryForm
from .models import Story


@login_required
def create_story(request):
    if request.method == 'POST':
        form = StoryForm(request.POST, request.FILES)
        if form.is_valid():
            story = form.save(commit=False)
            story.user = request.user
            story.save()
            return redirect('feed')
    else:
        form = StoryForm()
    return render(request, 'stories/create_story.html', {'form': form})


@login_required
def story_detail(request, pk):
    followed_ids = Follow.objects.filter(
        follower=request.user,
        is_approved=True,
    ).values_list('following_id', flat=True)
    story = get_object_or_404(
        Story.objects.filter(
            user_id__in=list(followed_ids) + [request.user.pk],
            created_at__gte=timezone.now() - timedelta(hours=24),
        ).select_related('user'),
        pk=pk,
    )
    return render(request, 'stories/story_detail.html', {'story': story})


@login_required
@require_POST
def delete_story(request, pk):
    story = get_object_or_404(Story, pk=pk, user=request.user)
    story.delete()
    return redirect('feed')
