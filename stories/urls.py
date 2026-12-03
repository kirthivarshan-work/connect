from django.urls import path

from . import views

urlpatterns = [
    path('create/', views.create_story, name='create_story'),
    path('<int:pk>/', views.story_detail, name='story_detail'),
    path('<int:pk>/delete/', views.delete_story, name='delete_story'),
]
