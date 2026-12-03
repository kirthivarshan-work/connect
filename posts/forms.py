from django import forms

from .models import Post


class PostForm(forms.ModelForm):

    class Meta:
        model = Post

        fields = [
            'caption',
            'image',
            'video',
        ]

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('image') and cleaned_data.get('video'):
            raise forms.ValidationError('Choose an image or a video, not both.')
        return cleaned_data