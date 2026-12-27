from django.contrib import admin
from .models import AnimeEntry, Attachment, Bookmark, Character, ContentItem, ExternalSyncSnapshot, Postcard, SiteSettings, TravelPlace

@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ['name','signature','updated_at']
@admin.register(ContentItem)
class ContentItemAdmin(admin.ModelAdmin):
    list_display = ['title','kind','visibility','is_featured','publish_at','updated_at']
    list_filter = ['kind','visibility','is_featured']
    search_fields = ['title','summary','body']
    prepopulated_fields = {'slug':('title',)}
@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = ['label','item','inline']
@admin.register(AnimeEntry)
class AnimeEntryAdmin(admin.ModelAdmin):
    list_display = ['title','season','section','status','progress','rating','is_public']
    list_filter = ['status','season','section','is_public']
    search_fields = ['title','review']
@admin.register(ExternalSyncSnapshot)
class ExternalSyncSnapshotAdmin(admin.ModelAdmin):
    list_display = ['service','external_key','last_pulled_at','last_pushed_at','last_error']
@admin.register(Character)
class CharacterAdmin(admin.ModelAdmin):
    list_display = ['name','work','is_favorite','is_home_guide','is_public']
    list_filter = ['is_favorite','is_home_guide','is_public']
@admin.register(TravelPlace)
class TravelPlaceAdmin(admin.ModelAdmin):
    list_display = ['name','level','parent','visited_at','is_public']
    list_filter = ['level','is_public']
@admin.register(Postcard)
class PostcardAdmin(admin.ModelAdmin):
    list_display = ['nickname','is_approved','replied_at','created_at']
    list_filter = ['is_approved']
@admin.register(Bookmark)
class BookmarkAdmin(admin.ModelAdmin):
    list_display = ['title','group','is_public']
    list_filter = ['group','is_public']
    search_fields = ['title','url','description']
