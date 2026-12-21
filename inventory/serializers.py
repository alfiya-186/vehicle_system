import re
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from .models import Booking, Vehicle


LETTERS_ONLY_PATTERN = re.compile(r"^[A-Za-z][A-Za-z\s.&'-]*$")
TEN_DIGITS_PATTERN = re.compile(r"^[0-9]{10}$")


def _validate_letters_only(value: str, field_label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise serializers.ValidationError(f"{field_label} cannot be blank.")
    if not LETTERS_ONLY_PATTERN.fullmatch(cleaned):
        raise serializers.ValidationError(
            f"{field_label} must contain letters only (no numbers)."
        )
    return cleaned


def _validate_vehicle_bookable(vehicle: Vehicle, start_date, end_date) -> None:
    # Check date overlaps first using half-open intervals [start_date, end_date)
    # so back-to-back rentals (end_date == next start_date) are permitted and
    # overlapping attempts return a specific conflict message even if the
    # vehicle is currently marked unavailable.
    has_overlap = Booking.objects.filter(
        vehicle=vehicle,
        start_date__lt=end_date,
        end_date__gt=start_date,
    ).exists()
    if has_overlap:
        raise serializers.ValidationError(
            {"non_field_errors": ["This vehicle is already booked for the selected dates."]}
        )

    if not vehicle.is_available:
        raise serializers.ValidationError(
            {"vehicle": ["This vehicle is currently unavailable for booking."]}
        )


class VehicleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vehicle
        fields = [
            "id",
            "name",
            "brand",
            "year",
            "price_per_day",
            "fuel_type",
            "is_available",
        ]
        read_only_fields = ["id"]

    def validate_name(self, value: str) -> str:
        return _validate_letters_only(value, "Vehicle name")

    def validate_brand(self, value: str) -> str:
        return _validate_letters_only(value, "Brand")

    def validate_year(self, value: int) -> int:
        max_year = timezone.localdate().year + 1
        if value < 1886 or value > max_year:
            raise serializers.ValidationError(
                f"Year must be between 1886 and {max_year}."
            )
        return value

    def validate_price_per_day(self, value: Decimal) -> Decimal:
        if value <= 0:
            raise serializers.ValidationError("Price per day must be greater than zero.")
        return value


class BookingSerializer(serializers.ModelSerializer):
    vehicle_name = serializers.CharField(source="vehicle.name", read_only=True)
    # Override the field without max_length so non-10-digit values receive a
    # single, clear validation message.
    customer_phone = serializers.CharField(trim_whitespace=True)

    class Meta:
        model = Booking
        fields = [
            "id",
            "vehicle",
            "vehicle_name",
            "customer_name",
            "customer_phone",
            "start_date",
            "end_date",
            "total_amount",
        ]
        read_only_fields = ["id", "vehicle_name", "total_amount"]

    def validate_customer_name(self, value: str) -> str:
        return _validate_letters_only(value, "Customer name")

    def validate_customer_phone(self, value: str) -> str:
        if not TEN_DIGITS_PATTERN.fullmatch(value):
            raise serializers.ValidationError(
                "Customer phone number must contain exactly 10 digits."
            )
        return value

    def validate_start_date(self, value):
        if value < timezone.localdate():
            raise serializers.ValidationError("Start date cannot be in the past.")
        return value

    def validate(self, attrs):
        start_date = attrs["start_date"]
        end_date = attrs["end_date"]
        vehicle = attrs["vehicle"]

        if end_date <= start_date:
            raise serializers.ValidationError(
                {"end_date": "End date must be after start date."}
            )

        _validate_vehicle_bookable(vehicle, start_date, end_date)
        return attrs

    def create(self, validated_data):
        # Lock the vehicle row inside a transaction so concurrent requests
        # cannot double-book the same vehicle or leave availability out of sync.
        # (On SQLite select_for_update is a no-op; on PostgreSQL it locks the row.)
        with transaction.atomic():
            vehicle = Vehicle.objects.select_for_update().get(
                pk=validated_data["vehicle"].pk
            )
            _validate_vehicle_bookable(
                vehicle,
                validated_data["start_date"],
                validated_data["end_date"],
            )
            total_amount = Booking.calculate_total(
                vehicle.price_per_day,
                validated_data["start_date"],
                validated_data["end_date"],
            )
            booking = Booking.objects.create(
                vehicle=vehicle,
                customer_name=validated_data["customer_name"],
                customer_phone=validated_data["customer_phone"],
                start_date=validated_data["start_date"],
                end_date=validated_data["end_date"],
                total_amount=total_amount,
            )
            vehicle.is_available = False
            vehicle.save(update_fields=["is_available"])
        return booking
