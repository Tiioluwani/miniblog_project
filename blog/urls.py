from django.urls import path

from .views import (
    PostListView,
    DraftPostListView,
    PostDetailView,
    PostCreateView,
    PostUpdateView,
    PostDeleteView,
)
from .search_views import search_posts, update_user_password

urlpatterns = [
    path("", PostListView.as_view(), name="post_list"),
    path("drafts/", DraftPostListView.as_view(), name="draft_post_list"),
    path("post/new/", PostCreateView.as_view(), name="post_create"),
    path("post/<slug:slug>/", PostDetailView.as_view(), name="post_detail"),
    path("post/<slug:slug>/edit/", PostUpdateView.as_view(), name="post_update"),
    path("post/<slug:slug>/delete/", PostDeleteView.as_view(), name="post_delete"),
    path("search/", search_posts, name="search"),
    path("update-password/", update_user_password, name="update_password"),
]
