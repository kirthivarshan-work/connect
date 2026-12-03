from django.urls import path
from . import views
from django.contrib.auth.views import LogoutView
urlpatterns = [
    path('register/',views.register_view,name='register'),
    path('profile/',views.profile_view,name='profile'),
    path('edit-profile/',views.edit_profile,name='edit_profile'),
    path('settings/', views.account_settings, name='account_settings'),
    path('saved/', views.saved_posts, name='saved_posts'),
    path('legal/<str:page>/', views.legal_page, name='legal_page'),
    path('users/<str:username>/',views.user_profile, name='user_profile'),
    path('logout/', LogoutView.as_view(next_page='/accounts/login/'),name='logout'),
    path('search/',views.search_users,name='search_users'),
    path('followers/<str:username>/',views.followers_list,name='followers_list'),
    path('following/<str:username>/',views.following_list,name='following_list'),
]
