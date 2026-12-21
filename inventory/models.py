from decimal import Decimal

from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.db.models import F, Q


phone_validator = RegexValidator(
    regex=r"^[0-9]{10}$",
    message="Customer phone number must contain exactly 10 digits.",
)


class Vehicle(models.Model):
    class FuelType(models.TextChoices):
        PETROL = "Petrol", "Petrol"
        DIESEL = "Diesel", "Diesel"
        ELECTRIC = "Electric", "Electric"
        HYBRID = "Hybrid", "Hybrid"

    name = models.CharField(max_length=120)
    brand = models.CharField(max_length=100)
    year = models.PositiveIntegerField(validators=[MinValueValidator(1886)])
    price_per_day = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    fuel_type = models.CharField(max_length=20, choices=FuelType.choices)
    is_available = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.brand} {self.name} ({self.year})"


class Booking(models.Model):
    vehicle = models.ForeignKey(
        Vehicle,
        on_delete=models.CASCADE,
        related_name="bookings",
    )
    customer_name = models.CharField(max_length=120)
    customer_phone = models.CharField(max_length=10, validators=[phone_validator])
    start_date = models.DateField()
    end_date = models.DateField()
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        editable=False,
    )

    class Meta:
        ordering = ["-start_date", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gt=F("start_date")),
                name="booking_end_date_after_start_date",
            )
        ]

    @staticmethod
    def calculate_total(price_per_day: Decimal, start_date, end_date) -> Decimal:
        rental_days = (end_date - start_date).days
        return Decimal(rental_days) * price_per_day

    def save(self, *args, **kwargs):
        # Compute total_amount for records created outside the API (e.g. Django Admin)
        # without overwriting the historical price snapshot on subsequent saves.
        if self.total_amount is None and self.vehicle_id and self.start_date and self.end_date:
            self.total_amount = self.calculate_total(
                self.vehicle.price_per_day,
                self.start_date,
                self.end_date,
            )
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.customer_name} - {self.vehicle.name} ({self.start_date} to {self.end_date})"
