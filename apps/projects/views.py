from django.views.generic import ListView, DetailView, CreateView, FormView, TemplateView
from django.db.models import Q
from django.urls import reverse_lazy
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.http import HttpResponse
from django import forms
from django.forms import formset_factory
from .models import Project, OpenRole, ProjectApplication


class OpenRoleForm(forms.Form):
    """Form for a single open role in project creation."""
    role_name = forms.CharField(
        max_length=100,
        label='Nama Role',
        widget=forms.TextInput(attrs={
            'placeholder': 'Contoh: Backend Developer, UI/UX Designer, Public Speaker, Content Creator, Treasurer',
            'class': 'w-full rounded-md border border-border bg-card px-3 py-2 text-sm text-foreground placeholder-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary transition-colors duration-200'
        })
    )
    slots_available = forms.IntegerField(
        min_value=1,
        initial=1,
        label='Jumlah Slot',
        widget=forms.NumberInput(attrs={
            'class': 'w-full rounded-md border border-border bg-card px-3 py-2 text-sm text-foreground placeholder-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary transition-colors duration-200'
        })
    )
    hours_per_week = forms.IntegerField(
        min_value=1,
        initial=10,
        label='Jam per Minggu',
        widget=forms.NumberInput(attrs={
            'class': 'w-full rounded-md border border-border bg-card px-3 py-2 text-sm text-foreground placeholder-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary transition-colors duration-200'
        })
    )
    description = forms.CharField(
        required=False,
        label='Deskripsi Role',
        widget=forms.Textarea(attrs={
            'rows': 2,
            'placeholder': 'Tanggung jawab dan deskripsi role ini',
            'class': 'w-full rounded-md border border-border bg-card px-3 py-2 text-sm text-foreground placeholder-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary transition-colors duration-200'
        })
    )
    skills_required = forms.CharField(
        label='Skill yang Dibutuhkan',
        help_text='Pisahkan dengan koma (contoh: Python, Public Speaking, Pitching, Content Writing, Finance)',
        widget=forms.TextInput(attrs={
            'placeholder': 'Python, Public Speaking, Pitching, Content Writing, Finance, Docker',
            'class': 'w-full rounded-md border border-border bg-card px-3 py-2 text-sm text-foreground placeholder-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary focus:border-primary transition-colors duration-200'
        })
    )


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

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        OpenRoleFormSet = formset_factory(OpenRoleForm, extra=1, min_num=0, validate_min=False)
        if self.request.POST:
            context['role_formset'] = OpenRoleFormSet(self.request.POST, prefix='roles')
        else:
            context['role_formset'] = OpenRoleFormSet(prefix='roles')
        return context

    def form_valid(self, form):
        form.instance.creator = self.request.user if self.request.user.is_authenticated else None
        context = self.get_context_data()
        role_formset = context['role_formset']

        if role_formset.is_valid():
            self.object = form.save()
            # Create open roles from formset
            for role_form in role_formset:
                if role_form.cleaned_data and not role_form.cleaned_data.get('DELETE', False):
                    role_data = role_form.cleaned_data
                    if role_data.get('role_name'):  # Only create if role_name is provided
                        OpenRole.objects.create(
                            project=self.object,
                            role_name=role_data['role_name'],
                            slots_available=role_data['slots_available'],
                            hours_per_week=role_data['hours_per_week'],
                            description=role_data['description'],
                            skills_required=role_data['skills_required'],
                            is_open=True,
                        )
            return redirect(self.get_success_url())
        else:
            return self.form_invalid(form)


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