from django.urls import include, path
from rest_framework.routers import SimpleRouter
from . import views
from .catalog import CatalogLookup
from .collection import CollectionComparison, OnlineCollection, OnlineProgress
from .status import OwnerStatus

owner = SimpleRouter()
owner.register("content", views.OwnerContent, basename="owner-content")
owner.register("anime", views.OwnerAnime, basename="owner-anime")
owner.register("characters", views.OwnerCharacters, basename="owner-characters")
owner.register("places", views.OwnerPlaces, basename="owner-places")
owner.register("bookmarks", views.OwnerBookmarks, basename="owner-bookmarks")
owner.register("postcards", views.OwnerPostcards, basename="owner-postcards")

urlpatterns = [
    path("site/", views.SiteView.as_view(), name="api-site"),
    path("session/", views.SessionView.as_view(), name="api-session"),
    path("content/", views.PublicContentList.as_view(), name="api-content"),
    path("content/<slug:slug>/", views.ContentDetail.as_view(), name="api-content-detail"),
    path("timeline/", views.PublicContentList.as_view(), name="api-timeline"),
    path("blog/", views.PublicContentList.as_view(kind="blog"), name="api-blog"),
    path("journal/", views.PublicContentList.as_view(kind="journal"), name="api-journal"),
    path("anime/", views.AnimeList.as_view(), name="api-anime"),
    path("characters/", views.CharacterList.as_view(), name="api-characters"),
    path("owner/characters/lookup/", CatalogLookup.as_view(service="characters"), name="api-character-lookup"),
    path("places/", views.TravelList.as_view(), name="api-places"),
    path("bookmarks/", views.BookmarkList.as_view(), name="api-bookmarks"),
    path("postcards/", views.PublicPostcardList.as_view(), name="api-postcards"),
    path("media/<slug:resource>/<int:pk>/", views.picture, name="api-picture"),
    path("owner/anime/lookup/", CatalogLookup.as_view(service="anime"), name="api-anime-lookup"),
    path("owner/anime/<int:pk>/compare/", CollectionComparison.as_view(), name="api-collection-comparison"),
    path("owner/anime/<int:pk>/sync/", OnlineCollection.as_view(), name="api-collection-sync"),
    path("owner/anime/<int:pk>/progress-sync/", OnlineProgress.as_view(), name="api-progress-sync"),
    path("owner/site/", views.OwnerSite.as_view(), name="api-owner-site"),
    path("owner/status/", OwnerStatus.as_view(), name="api-owner-status"),
    path("owner/content/preview/", views.OwnerPreview.as_view(), name="api-content-preview"),
    path("owner/content/<int:pk>/attachments/", views.OwnerAttachments.as_view()),
    path("owner/", include(owner.urls)),
]
