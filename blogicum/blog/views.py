from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import (
    require_http_methods, require_POST, require_safe,
)

from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post


POSTS_PER_PAGE = 10


def public_post_filter():
    return Q(is_published=True, category__is_published=True,
             pub_date__lte=timezone.now())


def get_post(request, post_id):
    visible = public_post_filter()
    if request.user.is_authenticated:
        visible |= Q(author=request.user)
    posts = Post.objects.filter(visible).select_related(
        'category', 'author', 'location',
    )
    return get_object_or_404(posts, pk=post_id)


def post_page(request, posts):
    posts = posts.select_related('author', 'category', 'location').annotate(
        comment_count=Count('comments'),
    ).order_by('-pub_date', '-pk')
    return Paginator(posts, POSTS_PER_PAGE).get_page(request.GET.get('page'))


@require_safe
def index(request):
    posts = Post.objects.filter(public_post_filter())
    return render(request, 'blog/index.html', {
        'page_obj': post_page(request, posts),
    })


@require_safe
def category_posts(request, category_slug):
    category = get_object_or_404(Category, slug=category_slug,
                                 is_published=True)
    posts = category.posts.filter(public_post_filter())
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': post_page(request, posts),
    })


@require_safe
def profile(request, username):
    user = get_object_or_404(get_user_model(), username=username)
    posts = user.posts.all()
    if request.user != user:
        posts = posts.filter(public_post_filter())
    return render(request, 'blog/profile.html', {
        'profile': user,
        'page_obj': post_page(request, posts),
    })


@login_required
@require_http_methods(['GET', 'POST'])
def edit_profile(request):
    data = request.POST if request.method == 'POST' else None
    form = ProfileForm(data, instance=request.user)
    if form.is_valid():
        user = form.save()
        return redirect('blog:profile', username=user.username)
    return render(request, 'blog/user.html', {'form': form})


def render_post(request, post, form):
    return render(request, 'blog/detail.html', {
        'post': post,
        'form': form,
        'comments': post.comments.select_related('author'),
    })


@require_safe
def post_detail(request, post_id):
    return render_post(request, get_post(request, post_id), CommentForm())


def post_form(request, post=None):
    if request.method == 'POST':
        return PostForm(request.POST, request.FILES, instance=post)
    return PostForm(instance=post)


@login_required
@require_http_methods(['GET', 'POST'])
def create_post(request):
    form = post_form(request)
    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
@require_http_methods(['GET', 'POST'])
def edit_post(request, post_id):
    post = get_post(request, post_id)
    if post.author != request.user:
        return redirect(post)

    form = post_form(request, post)
    if form.is_valid():
        return redirect(form.save())
    return render(request, 'blog/create.html', {'form': form})


@login_required
@require_http_methods(['GET', 'POST'])
def delete_post(request, post_id):
    post = get_post(request, post_id)
    if post.author != request.user:
        return redirect(post)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {
        'form': PostForm(instance=post),
    })


@login_required
@require_POST
def add_comment(request, post_id):
    post = get_post(request, post_id)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()
        return redirect(post)
    return render_post(request, post, form)


@login_required
@require_http_methods(['GET', 'POST'])
def edit_comment(request, post_id, comment_id):
    post = get_post(request, post_id)
    comment = get_object_or_404(Comment, pk=comment_id, post=post)
    if comment.author != request.user:
        return redirect(post)
    data = request.POST if request.method == 'POST' else None
    form = CommentForm(data, instance=comment)
    if form.is_valid():
        form.save()
        return redirect(post)
    return render(request, 'blog/comment.html', {
        'form': form,
        'comment': comment,
    })


@login_required
@require_http_methods(['GET', 'POST'])
def delete_comment(request, post_id, comment_id):
    post = get_post(request, post_id)
    comment = get_object_or_404(Comment, pk=comment_id, post=post)
    if comment.author != request.user:
        return redirect(post)
    if request.method == 'POST':
        comment.delete()
        return redirect(post)
    return render(request, 'blog/comment.html', {'comment': comment})
