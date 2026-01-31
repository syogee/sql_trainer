from django.db import models
from django.core.validators import MinValueValidator

class Question(models.Model):
    title = models.CharField(max_length=200)
    prompt = models.TextField(help_text="Describe the task for the learner")
    hint = models.TextField(blank=True)
    seed_sql = models.TextField(
        help_text="DDL + INSERTs to create dataset for this question (runs on 'practice' DB)."
    )
    solution_sql = models.TextField(
        help_text="Reference SELECT used to check correctness."
    )
    order_matters = models.BooleanField(
        default=False,
        help_text="If false, compare result sets ignoring order."
    )
    max_rows = models.PositiveIntegerField(
        default=1000,
        validators=[MinValueValidator(1)],
        help_text="Cap result size shown to learners."
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"[{self.id}] {self.title}"