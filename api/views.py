from rest_framework.generics import ListAPIView
from django.db.models import Q

from posts.models import Post
from interactions.models import Follow

from .serializers import PostSerializer


class PostListAPIView(ListAPIView):
    serializer_class = PostSerializer

    def get_queryset(self):
        followed_ids = Follow.objects.filter(
            follower=self.request.user,
            is_approved=True,
        ).values_list('following_id', flat=True)
        return Post.objects.filter(
            Q(author=self.request.user)
            | Q(author__is_private=False)
            | Q(author__id__in=followed_ids)
        ).select_related('author').order_by('-created_at')