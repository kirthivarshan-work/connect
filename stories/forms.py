from django import forms

from .models import Story


class StoryForm(forms.ModelForm):
    class Meta:
        model = Story
        fields = ('image', 'video', 'caption')

    def clean(self):
        cleaned_data = super().clean()
        has_image = bool(cleaned_data.get('image'))
        has_video = bool(cleaned_data.get('video'))
        if has_image == has_video:
            raise forms.ValidationError('Add exactly one image or video to your story.')
        return cleaned_data
