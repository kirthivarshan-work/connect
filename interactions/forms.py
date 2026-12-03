from django import forms

from .models import Comment


class CommentForm(forms.ModelForm):

    class Meta:
        model = Comment

        fields = [
            'content'
        ]

        widgets = {
            'content': forms.TextInput(
                attrs={
                    'placeholder': 'Write a comment...'
                }
            )
        }