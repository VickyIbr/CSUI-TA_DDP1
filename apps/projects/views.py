from django.views.generic import ListView, DetailView, CreateView, FormView, TemplateView
from django.db.models import Q
from django.urls import reverse_lazy
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.http import HttpResponse
from django import forms
from .models import Project, OpenRole, ProjectApplication


class ProjectListView(ListView):
    """Display the recruitment board with open projects and roles."""
    model = Project
    template_name = 'projects/list.html'
    context_object_name = 'projects'
    paginate_by = 12

    def get_queryset(self):
        queryset = Project.objects.filter(status=Project.Status.OPEN).prefetch_related('roles')

        # Category filter
        category = self.request.GET.get('category')
        if category:
            queryset = queryset.filter(category=category)

        # Search filter
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) |
                Q(description__icontains=search) |
                Q(organization__icontains=search) |
                Q(target_output__icontains=search)
            )

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['categories'] = Project.Category.choices
        context['active_category'] = self.request.GET.get('category', '')
        context['search_query'] = self.request.GET.get('search', '')
        return context


class ProjectDetailView(DetailView):
    """Display project detail with open roles."""
    model = Project
    template_name = 'projects/detail.html'
    context_object_name = 'project'
    slug_url_kwarg = 'slug'
    slug_field = 'slug'

    def get_queryset(self):
        return Project.objects.prefetch_related('roles')


from django import forms


class ProjectCreateView(CreateView):
    """Create a new project with initial open roles."""
    model = Project
    template_name = 'projects/form.html'
    fields = [
        'title', 'category', 'description', 'target_output', 'organization',
        'start_date', 'end_date', 'is_creator_leader'
    ]
    success_url = reverse_lazy('projects:list')

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        # Use native HTML5 date picker for date fields
        form.fields['start_date'].widget = forms.DateInput(attrs={'type': 'date', 'class': 'w-full rounded-md border border-border bg-card px-3 py-2 text-sm text-foreground placeholder-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary transition-colors duration-200'})
        form.fields['end_date'].widget = forms.DateInput(attrs={'type': 'date', 'class': 'w-full rounded-md border border-border bg-card px-3 py-2 text-sm text-foreground placeholder-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary transition-colors duration-200'})
        return form

    def form_valid(self, form):
        form.instance.creator = self.request.user if self.request.user.is_authenticated else None
        return super().form_valid(form)


class ApplyView(FormView):
    """Handle application submission for an open role via HTMX modal."""
    template_name = 'projects/_apply_modal.html'
    success_url = reverse_lazy('projects:list')

    def get_form_class(self):
        from django import forms

        class ApplyForm(forms.Form):
            applicant_name = forms.CharField(max_length=150, label='Nama Lengkap')
            applicant_email = forms.EmailField(label='Email')
            applicant_faculty = forms.CharField(max_length=100, initial='Fasilkom UI', label='Fakultas')
            cover_letter = forms.CharField(widget=forms.Textarea(attrs={'rows': 4}), label='Cover Letter / Motivation')
            portfolio_url = forms.URLField(required=False, label='Portfolio / GitHub URL')
            resume_url = forms.URLField(required=False, label='CV / Resume URL')

        return ApplyForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        role = get_object_or_404(OpenRole, pk=self.kwargs['role_id'], project__slug=self.kwargs['slug'])
        context['role'] = role
        context['project'] = role.project
        return context

    def form_valid(self, form):
        role = get_object_or_404(OpenRole, pk=self.kwargs['role_id'], project__slug=self.kwargs['slug'])

        if not role.is_open:
            messages.error(self.request, 'Role ini sudah ditutup.')
            return self.form_invalid(form)

        application = ProjectApplication.objects.create(
            role=role,
            applicant=self.request.user if self.request.user.is_authenticated else None,
            applicant_name=form.cleaned_data['applicant_name'],
            applicant_email=form.cleaned_data['applicant_email'],
            applicant_faculty=form.cleaned_data['applicant_faculty'],
            cover_letter=form.cleaned_data['cover_letter'],
            portfolio_url=form.cleaned_data['portfolio_url'],
            resume_url=form.cleaned_data['resume_url'],
        )

        messages.success(self.request, 'Lamaran Anda berhasil dikirim!')

        # Return empty response to close modal
        response = HttpResponse('')
        response['HX-Trigger'] = 'applicationSubmitted'
        return response

    def form_invalid(self, form):
        return self.render_to_response(self.get_context_data(form=form))


class ProjectManagementView(LoginRequiredMixin, UserPassesTestMixin, DetailView):
    """Management dashboard for project creator to review applications and manage status."""
    model = Project
    template_name = 'projects/manage.html'
    context_object_name = 'project'
    slug_url_kwarg = 'slug'
    slug_field = 'slug'

    def test_func(self):
        project = self.get_object()
        return project.creator == self.request.user or self.request.user.is_superuser

    def get_queryset(self):
        return Project.objects.prefetch_related('roles__applications')

    def post(self, request, *args, **kwargs):
        project = self.get_object()
        action = request.POST.get('action')

        if action == 'accept_application':
            application = get_object_or_404(ProjectApplication, pk=request.POST.get('application_id'), role__project=project)
            application.status = ProjectApplication.Status.ACCEPTED
            application.save()
            messages.success(request, 'Lamaran diterima!')

        elif action == 'reject_application':
            application = get_object_or_404(ProjectApplication, pk=request.POST.get('application_id'), role__project=project)
            application.status = ProjectApplication.Status.REJECTED
            application.save()
            messages.success(request, 'Lamaran ditolak.')

        elif action == 'toggle_role':
            role = get_object_or_404(OpenRole, pk=request.POST.get('role_id'), project=project)
            role.is_open = not role.is_open
            role.save()
            messages.success(request, f'Role {"dibuka" if role.is_open else "ditutup"}.')

        elif action == 'update_status':
            new_status = request.POST.get('status')
            if new_status in Project.Status.values:
                project.status = new_status
                project.save()
                messages.success(request, 'Status proyek diperbarui.')

        return redirect('projects:manage', slug=project.slug)