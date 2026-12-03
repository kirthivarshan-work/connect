from rest_framework import serializers
from posts.models import Post

class PostSerializer(serializers.ModelSerializer):

    author = serializers.CharField(
        source='author.username',
        read_only=True
    )

    class Meta:
        model = Post

        fields = [
            'id',
            'author',
            'caption',
            'image',
            'video',
            'created_at'
        ]