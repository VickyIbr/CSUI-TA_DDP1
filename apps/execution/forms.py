"""Forms for project milestones and 360-degree peer evaluations."""

from django import forms
from django.contrib.auth import get_user_model

from apps.execution.models import Milestone
from apps.execution.services import get_team_user_ids


class MilestoneForm(forms.ModelForm):
    """Create a checklist milestone assigned to a team member."""

    class Meta:
        model = Milestone
        fields = ['title', 'assignee', 'due_date']
        widgets = {
            'due_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, project=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assignee'].required = False
        if project is not None:
            User = get_user_model()
            self.fields['assignee'].queryset = User.objects.filter(
                id__in=get_team_user_ids(project)
            ).order_by('username')


class PeerReviewForm(forms.Form):
    """Score reliability, communication, and contribution from 1 to 5."""

    reliability = forms.IntegerField(min_value=1, max_value=5, initial=5, label='Ketepatan Waktu')
    communication = forms.IntegerField(min_value=1, max_value=5, initial=5, label='Komunikasi')
    contribution = forms.IntegerField(min_value=1, max_value=5, initial=5, label='Kontribusi')
