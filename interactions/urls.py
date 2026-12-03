from django.urls import path
from . import views
urlpatterns = [
    path('messages/', views.inbox, name='inbox'),
    path('messages/start/<str:username>/', views.start_conversation, name='start_conversation'),
    path('messages/<int:conversation_id>/', views.conversation_view, name='conversation'),
    path('messages/<int:conversation_id>/send/', views.send_message, name='send_message'),
    path('notifications/', views.notifications_view, name='notifications'),
    path('notifications/read/', views.mark_notifications_read, name='mark_notifications_read'),
    path('notifications/push/subscribe/', views.save_push_subscription, name='save_push_subscription'),
    path('notifications/push/unsubscribe/', views.delete_push_subscription, name='delete_push_subscription'),
    path('follow/<str:username>/',views.follow_user, name='follow_user'),
    path('unfollow/<str:username>/',views.unfollow_user,name='unfollow_user'),
    path('like/<int:post_id>/',views.like_post,name='like_post'),
    path('unlike/<int:post_id>/',views.unlike_post,name='unlike_post'),
    path('post/<int:post_id>/save/', views.toggle_saved_post, name='toggle_saved_post'),
    path('post/<int:post_id>/repost/', views.toggle_repost, name='toggle_repost'),
    path('comment/<int:post_id>/',views.add_comment,name='add_comment'),
    path('comment/delete/<int:comment_id>/',views.delete_comment,name='delete_comment'),
    path('reply/<int:comment_id>/',views.reply_comment,name='reply_comment'),
    path('remove-follower/<str:username>/', views.remove_follower, name='remove_follower'),
    path('follow-requests/<str:username>/accept/', views.accept_follow_request, name='accept_follow_request'),
]