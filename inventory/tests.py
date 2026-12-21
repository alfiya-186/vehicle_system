from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Booking, Vehicle


class VehicleAPITests(APITestCase):
    def setUp(self):
        self.list_url = reverse("vehicle-list")
        self.toyota = Vehicle.objects.create(
            name="Camry",
            brand="Toyota",
            year=2024,
            price_per_day=Decimal("60.00"),
            fuel_type=Vehicle.FuelType.HYBRID,
            is_available=True,
        )
        self.tesla = Vehicle.objects.create(
            name="Model 3",
            brand="Tesla",
            year=2025,
            price_per_day=Decimal("100.00"),
            fuel_type=Vehicle.FuelType.ELECTRIC,
            is_available=False,
        )
        self.ford = Vehicle.objects.create(
            name="Ranger",
            brand="Ford",
            year=2023,
            price_per_day=Decimal("85.50"),
            fuel_type=Vehicle.FuelType.DIESEL,
            is_available=True,
        )

    def test_create_vehicle(self):
        payload = {
            "name": "Corolla",
            "brand": "Toyota",
            "year": 2024,
            "price_per_day": "45.00",
            "fuel_type": "Petrol",
        }
        response = self.client.post(self.list_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Vehicle.objects.count(), 4)
        self.assertEqual(response.data["name"], "Corolla")
        self.assertEqual(response.data["fuel_type"], "Petrol")
        self.assertTrue(response.data["is_available"])

    def test_list_vehicles(self):
        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 3)

    def test_retrieve_update_delete_vehicle(self):
        detail_url = reverse("vehicle-detail", args=[self.toyota.id])

        get_response = self.client.get(detail_url)
        self.assertEqual(get_response.status_code, status.HTTP_200_OK)
        self.assertEqual(get_response.data["name"], "Camry")

        put_payload = {
            "name": "Camry SE",
            "brand": "Toyota",
            "year": 2024,
            "price_per_day": "65.00",
            "fuel_type": "Hybrid",
            "is_available": True,
        }
        put_response = self.client.put(detail_url, put_payload, format="json")
        self.assertEqual(put_response.status_code, status.HTTP_200_OK)
        self.toyota.refresh_from_db()
        self.assertEqual(self.toyota.name, "Camry SE")
        self.assertEqual(self.toyota.price_per_day, Decimal("65.00"))

        delete_response = self.client.delete(detail_url)
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Vehicle.objects.filter(id=self.toyota.id).exists())

    def test_filter_vehicles_by_brand_case_insensitive(self):
        response = self.client.get(self.list_url, {"brand": "toyota"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], "Camry")

    def test_filter_vehicles_by_fuel_type(self):
        response = self.client.get(self.list_url, {"fuel_type": "Electric"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], "Model 3")

    def test_filter_vehicles_by_availability(self):
        available_resp = self.client.get(self.list_url, {"is_available": "true"})
        self.assertEqual(available_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(available_resp.data), 2)

        unavailable_resp = self.client.get(self.list_url, {"is_available": "false"})
        self.assertEqual(unavailable_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(unavailable_resp.data), 1)
        self.assertEqual(unavailable_resp.data[0]["name"], "Model 3")

    def test_reject_invalid_vehicle_values(self):
        payload = {
            "name": "   ",
            "brand": "7878",
            "year": 1800,
            "price_per_day": "-10.00",
            "fuel_type": "Nuclear",
        }
        response = self.client.post(self.list_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data)
        self.assertIn("brand", response.data)
        self.assertIn("year", response.data)
        self.assertIn("price_per_day", response.data)
        self.assertIn("fuel_type", response.data)

    def test_reject_numeric_only_name_non_numeric_price_and_missing_year(self):
        payload = {
            "name": "979",
            "brand": "Toyota123",
            "year": "",
            "price_per_day": "khkhk",
            "fuel_type": "Petrol",
        }
        response = self.client.post(self.list_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data)
        self.assertIn("brand", response.data)
        self.assertIn("year", response.data)
        self.assertIn("price_per_day", response.data)

    def test_allow_valid_vehicle_name_and_hyphenated_brand(self):
        payload = {
            "name": "Innova Crysta",
            "brand": "Toyota",
            "year": 2024,
            "price_per_day": "2500.00",
            "fuel_type": "Diesel",
            "is_available": True,
        }
        response = self.client.post(self.list_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        payload_2 = {
            "name": "Camry",
            "brand": "Mercedes-Benz",
            "year": 2025,
            "price_per_day": "3200.00",
            "fuel_type": "Electric",
            "is_available": True,
        }
        response_2 = self.client.post(self.list_url, payload_2, format="json")
        self.assertEqual(response_2.status_code, status.HTTP_201_CREATED)

        # Numbers inside name are also rejected per strict letters-only rule
        bad_name_resp = self.client.post(
            self.list_url,
            {
                "name": "Model 3",
                "brand": "Tesla",
                "year": 2025,
                "price_per_day": "3000.00",
                "fuel_type": "Electric",
            },
            format="json",
        )
        self.assertEqual(bad_name_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", bad_name_resp.data)


class BookingAPITests(APITestCase):
    def setUp(self):
        self.list_url = reverse("booking-list")
        self.today = timezone.localdate()
        self.vehicle = Vehicle.objects.create(
            name="Prius",
            brand="Toyota",
            year=2024,
            price_per_day=Decimal("75.50"),
            fuel_type=Vehicle.FuelType.HYBRID,
            is_available=True,
        )

    def _booking_payload(self, **overrides):
        data = {
            "vehicle": self.vehicle.id,
            "customer_name": "Aarav Sharma",
            "customer_phone": "9876543210",
            "start_date": str(self.today + timedelta(days=1)),
            "end_date": str(self.today + timedelta(days=4)),
        }
        data.update(overrides)
        return data

    def test_successful_booking_calculates_total_and_marks_unavailable(self):
        response = self.client.post(self.list_url, self._booking_payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(response.data["total_amount"]), Decimal("226.50"))
        self.assertEqual(response.data["vehicle_name"], "Prius")

        self.vehicle.refresh_from_db()
        self.assertFalse(self.vehicle.is_available)

        detail_url = reverse("booking-detail", args=[response.data["id"]])
        detail_response = self.client.get(detail_url)
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_response.data["customer_name"], "Aarav Sharma")

        list_response = self.client.get(self.list_url)
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_response.data), 1)

    def test_client_cannot_override_total_amount(self):
        payload = self._booking_payload(total_amount="1.00")
        response = self.client.post(self.list_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(response.data["total_amount"]), Decimal("226.50"))

    def test_invalid_customer_name_rejected(self):
        for bad_name in ("   ", "979", "Aarav123"):
            with self.subTest(customer_name=bad_name):
                response = self.client.post(
                    self.list_url,
                    self._booking_payload(customer_name=bad_name),
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("customer_name", response.data)

    def test_invalid_phone_numbers_rejected(self):
        for bad_phone in ("12345", "98765432101", "98765abcde", "987-654-32"):
            with self.subTest(phone=bad_phone):
                response = self.client.post(
                    self.list_url,
                    self._booking_payload(customer_phone=bad_phone),
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("customer_phone", response.data)

    def test_past_start_date_rejected(self):
        payload = self._booking_payload(
            start_date=str(self.today - timedelta(days=1)),
            end_date=str(self.today + timedelta(days=2)),
        )
        response = self.client.post(self.list_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("start_date", response.data)

    def test_end_date_before_start_date_rejected(self):
        payload = self._booking_payload(
            start_date=str(self.today + timedelta(days=5)),
            end_date=str(self.today + timedelta(days=3)),
        )
        response = self.client.post(self.list_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("end_date", response.data)

    def test_end_date_equal_to_start_date_rejected(self):
        same_day = str(self.today + timedelta(days=2))
        payload = self._booking_payload(start_date=same_day, end_date=same_day)
        response = self.client.post(self.list_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("end_date", response.data)

    def test_overlapping_booking_rejected_even_if_vehicle_available(self):
        Booking.objects.create(
            vehicle=self.vehicle,
            customer_name="Existing Customer",
            customer_phone="9999999999",
            start_date=self.today + timedelta(days=2),
            end_date=self.today + timedelta(days=6),
        )
        overlapping_ranges = [
            (2, 6),  # Exact same dates
            (1, 3),  # Overlaps start
            (5, 8),  # Overlaps end
            (3, 5),  # Contained inside existing booking
        ]
        for start_offset, end_offset in overlapping_ranges:
            with self.subTest(start=start_offset, end=end_offset):
                response = self.client.post(
                    self.list_url,
                    self._booking_payload(
                        start_date=str(self.today + timedelta(days=start_offset)),
                        end_date=str(self.today + timedelta(days=end_offset)),
                    ),
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("already booked", str(response.data).lower())

        self.assertEqual(Booking.objects.count(), 1)

    def test_back_to_back_booking_allowed_when_vehicle_is_available(self):
        Booking.objects.create(
            vehicle=self.vehicle,
            customer_name="First Customer",
            customer_phone="9999999999",
            start_date=self.today + timedelta(days=1),
            end_date=self.today + timedelta(days=3),
        )
        response = self.client.post(
            self.list_url,
            self._booking_payload(
                start_date=str(self.today + timedelta(days=3)),
                end_date=str(self.today + timedelta(days=5)),
            ),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(response.data["total_amount"]), Decimal("151.00"))
        self.vehicle.refresh_from_db()
        self.assertFalse(self.vehicle.is_available)

    def test_booking_unavailable_vehicle_rejected(self):
        self.vehicle.is_available = False
        self.vehicle.save(update_fields=["is_available"])

        response = self.client.post(self.list_url, self._booking_payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("vehicle", response.data)
        self.assertEqual(Booking.objects.count(), 0)

    def test_booking_update_and_delete_not_allowed(self):
        booking = Booking.objects.create(
            vehicle=self.vehicle,
            customer_name="Read Only Test",
            customer_phone="9876543210",
            start_date=self.today + timedelta(days=1),
            end_date=self.today + timedelta(days=2),
        )
        detail_url = reverse("booking-detail", args=[booking.id])

        put_resp = self.client.put(detail_url, self._booking_payload(), format="json")
        del_resp = self.client.delete(detail_url)

        self.assertEqual(put_resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(del_resp.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_model_check_constraint_rejects_invalid_dates(self):
        with self.assertRaises(IntegrityError):
            Booking.objects.create(
                vehicle=self.vehicle,
                customer_name="DB Constraint",
                customer_phone="9876543210",
                start_date=self.today + timedelta(days=5),
                end_date=self.today + timedelta(days=5),
                total_amount=Decimal("0.00"),
            )

    def test_model_save_auto_calculates_total_without_overwriting_snapshot(self):
        booking = Booking.objects.create(
            vehicle=self.vehicle,
            customer_name="Snapshot Test",
            customer_phone="9876543210",
            start_date=self.today + timedelta(days=1),
            end_date=self.today + timedelta(days=3),
        )
        self.assertEqual(booking.total_amount, Decimal("151.00"))

        self.vehicle.price_per_day = Decimal("200.00")
        self.vehicle.save(update_fields=["price_per_day"])

        booking.customer_name = "Snapshot Updated"
        booking.save()
        booking.refresh_from_db()
        self.assertEqual(booking.total_amount, Decimal("151.00"))
