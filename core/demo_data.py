"""Generate upload templates and two synthetic demo datasets for CampaignEquity."""

from pathlib import Path
import numpy as np
import pandas as pd
from faker import Faker


def create_upload_templates(output_dir: str = "templates") -> None:
    """Create CSV and XLSX upload templates with one example row each."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    templates = {
        "campaigns": pd.DataFrame(
            [
                {
                    "date": "2026-01-15",
                    "channel": "Google Search",
                    "campaign_name": "Local Bakery Near Me",
                    "spend": 250.00,
                    "impressions": 4200,
                    "clicks": 310,
                    "conversions": 28,
                    "revenue": 980.00,
                }
            ]
        ),
        "expenses": pd.DataFrame(
            [
                {
                    "date": "2026-01-10",
                    "channel": "Local Print & Flyers",
                    "vendor": "Pilsen Print Shop",
                    "description": "500 neighborhood menu flyers",
                    "amount": 120.00,
                }
            ]
        ),
        "conversions": pd.DataFrame(
            [
                {
                    "date": "2026-01-15",
                    "order_or_signup_id": "ORD-10001",
                    "value": 35.00,
                    "source_reported": "Google Search",
                    "new_or_returning": "new",
                    "zip": "60608",
                }
            ]
        ),
        "survey": pd.DataFrame(
            [
                {
                    "response_date": "2026-01-16",
                    "heard_about_us": "Word of Mouth",
                    "language": "Spanish",
                    "age_band": "25-34",
                    "zip": "60608",
                    "would_return": 5,
                }
            ]
        ),
    }

    for name, df in templates.items():
        df.to_csv(out / f"{name}_template.csv", index=False)
        df.to_excel(out / f"{name}_template.xlsx", index=False)


def generate_bakery_demo(output_dir: str = "data/demo/bakery", seed: int = 42) -> None:
    """Generate 12 months of synthetic marketing data for a fictional Pilsen bakery."""
    rng = np.random.default_rng(seed)
    fake = Faker()
    Faker.seed(seed)

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    dates = pd.date_range("2025-12-01", "2026-11-30", freq="W-MON")
    campaign_rows, expense_rows, conversion_rows = [], [], []
    order_counter = 10000

    for week_idx, dt in enumerate(dates):
        date_str = dt.strftime("%Y-%m-%d")

        # 1. Google Search (healthy ROAS)
        g_spend = float(rng.uniform(180, 320))
        g_clicks = int(g_spend * rng.uniform(1.1, 1.5))
        g_conv = max(1, int(g_clicks * rng.uniform(0.08, 0.12)))
        g_rev = round(g_conv * rng.uniform(28, 38), 2)
        campaign_rows.append(
            {
                "date": date_str,
                "channel": "Google Search",
                "campaign_name": "Pilsen Bakery Search",
                "spend": round(g_spend, 2),
                "impressions": g_clicks * int(rng.uniform(10, 16)),
                "clicks": g_clicks,
                "conversions": g_conv,
                "revenue": g_rev,
            }
        )

        # 2. Instagram Boost (rising spend over time with flat conversions -> planted waste)
        ig_spend = round(280.0 + week_idx * 7.5 + float(rng.uniform(-20, 20)), 2)
        ig_clicks = int(ig_spend * rng.uniform(0.85, 1.15))
        ig_conv = max(2, int(rng.uniform(5, 8)))
        ig_rev = round(ig_conv * rng.uniform(24, 32), 2)
        campaign_rows.append(
            {
                "date": date_str,
                "channel": "Instagram Boost",
                "campaign_name": "Weekend Pastry Boost",
                "spend": ig_spend,
                "impressions": ig_clicks * int(rng.uniform(18, 28)),
                "clicks": ig_clicks,
                "conversions": ig_conv,
                "revenue": ig_rev,
            }
        )

        # 3. Facebook Ads (two overlapping campaigns + zero-conversion drain later)
        fb_spend = float(rng.uniform(140, 220))
        fb_clicks = int(fb_spend * rng.uniform(0.7, 1.0))
        fb_conv = 0 if week_idx > 30 else max(0, int(fb_clicks * rng.uniform(0.01, 0.03)))
        fb_rev = round(fb_conv * rng.uniform(25, 35), 2)
        campaign_rows.append(
            {
                "date": date_str,
                "channel": "Facebook Ads",
                "campaign_name": "Catering Promo A",
                "spend": round(fb_spend, 2),
                "impressions": fb_clicks * int(rng.uniform(20, 35)),
                "clicks": fb_clicks,
                "conversions": fb_conv,
                "revenue": fb_rev,
            }
        )
        # Overlapping second campaign on Facebook Ads
        campaign_rows.append(
            {
                "date": date_str,
                "channel": "Facebook Ads",
                "campaign_name": "Catering Promo B (Retargeting)",
                "spend": round(float(rng.uniform(60, 100)), 2),
                "impressions": int(rng.uniform(900, 1500)),
                "clicks": int(rng.uniform(25, 45)),
                "conversions": 0 if week_idx > 25 else 1,
                "revenue": 0.0 if week_idx > 25 else 30.0,
            }
        )

        # 4. Offline Local Print & Flyers
        if dt.day <= 7:
            expense_rows.append(
                {
                    "date": date_str,
                    "channel": "Local Print & Flyers",
                    "vendor": "18th Street Community Print",
                    "description": "Monthly neighborhood flyer drop",
                    "amount": 140.00,
                }
            )

        # 5. Email Newsletter
        email_spend = 25.00
        email_clicks = int(rng.uniform(60, 110))
        email_conv = int(email_clicks * rng.uniform(0.14, 0.22))
        campaign_rows.append(
            {
                "date": date_str,
                "channel": "Email Newsletter",
                "campaign_name": "Weekly Specials List",
                "spend": email_spend,
                "impressions": 1200,
                "clicks": email_clicks,
                "conversions": email_conv,
                "revenue": round(email_conv * rng.uniform(30, 42), 2),
            }
        )

        for ch, conv_cnt in [
            ("Google Search", g_conv),
            ("Instagram Boost", ig_conv),
            ("Facebook Ads", fb_conv),
            ("Email Newsletter", email_conv),
        ]:
            for _ in range(conv_cnt):
                order_counter += 1
                conversion_rows.append(
                    {
                        "date": date_str,
                        "order_or_signup_id": f"ORD-{order_counter}",
                        "value": round(float(rng.uniform(22, 48)), 2),
                        "source_reported": ch,
                        "new_or_returning": "returning"
                        if ch == "Email Newsletter"
                        else rng.choice(["new", "returning"], p=[0.7, 0.3]),
                        "zip": rng.choice(["60608", "60616", "60609", "60607"]),
                    }
                )

    survey_rows = [
        {
            "response_date": fake.date_between(start_date="-1y", end_date="today").strftime("%Y-%m-%d"),
            "heard_about_us": rng.choice(
                ["Word of Mouth", "Local Print & Flyers", "Google Search", "Instagram Boost", "Email Newsletter"],
                p=[0.38, 0.24, 0.20, 0.12, 0.06],
            ),
            "language": rng.choice(["English", "Spanish"], p=[0.55, 0.45]),
            "age_band": rng.choice(["18-24", "25-34", "35-44", "45-54", "55+"], p=[0.15, 0.35, 0.25, 0.15, 0.10]),
            "zip": rng.choice(["60608", "60616", "60609", "60607"], p=[0.50, 0.20, 0.20, 0.10]),
            "would_return": int(rng.choice([3, 4, 5], p=[0.10, 0.30, 0.60])),
        }
        for _ in range(240)
    ]

    pd.DataFrame(campaign_rows).to_csv(out / "demo_campaigns.csv", index=False)
    pd.DataFrame(expense_rows).to_csv(out / "demo_expenses.csv", index=False)
    pd.DataFrame(conversion_rows).to_csv(out / "demo_conversions.csv", index=False)
    pd.DataFrame(survey_rows).to_csv(out / "demo_survey.csv", index=False)


def generate_nonprofit_demo(output_dir: str = "data/demo/nonprofit", seed: int = 99) -> None:
    """Generate 12 months of synthetic data for a fictional Chicago youth arts nonprofit."""
    rng = np.random.default_rng(seed)
    fake = Faker()
    Faker.seed(seed)

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    dates = pd.date_range("2025-12-01", "2026-11-30", freq="W-MON")
    campaign_rows, expense_rows, conversion_rows = [], [], []
    signup_counter = 50000

    for week_idx, dt in enumerate(dates):
        date_str = dt.strftime("%Y-%m-%d")

        # 1. Google Ad Grants / Search (strong program signups)
        g_spend = float(rng.uniform(120, 210))
        g_clicks = int(g_spend * rng.uniform(1.3, 1.8))
        g_conv = max(2, int(g_clicks * rng.uniform(0.09, 0.14)))
        campaign_rows.append(
            {
                "date": date_str,
                "channel": "Google Search",
                "campaign_name": "Youth Summer Arts Enrollment",
                "spend": round(g_spend, 2),
                "impressions": g_clicks * int(rng.uniform(12, 18)),
                "clicks": g_clicks,
                "conversions": g_conv,
                "revenue": round(g_conv * 50.0, 2),
            }
        )

        # 2. Instagram Ads (high CPA donor campaign waste)
        ig_spend = float(rng.uniform(260, 420))
        ig_clicks = int(ig_spend * rng.uniform(0.8, 1.1))
        ig_conv = max(1, int(rng.uniform(2, 4)))
        campaign_rows.append(
            {
                "date": date_str,
                "channel": "Instagram Ads",
                "campaign_name": "Annual Gala Donor Drive",
                "spend": round(ig_spend, 2),
                "impressions": ig_clicks * int(rng.uniform(22, 32)),
                "clicks": ig_clicks,
                "conversions": ig_conv,
                "revenue": round(ig_conv * 45.0, 2),
            }
        )

        # 3. Facebook Events (zero-conversion waste in Q3/Q4)
        fb_spend = float(rng.uniform(110, 180))
        fb_clicks = int(fb_spend * rng.uniform(0.6, 0.9))
        fb_conv = 0 if week_idx >= 26 else max(0, int(rng.uniform(0, 2)))
        campaign_rows.append(
            {
                "date": date_str,
                "channel": "Facebook Ads",
                "campaign_name": "Community Open House Boost",
                "spend": round(fb_spend, 2),
                "impressions": fb_clicks * int(rng.uniform(25, 40)),
                "clicks": fb_clicks,
                "conversions": fb_conv,
                "revenue": round(fb_conv * 25.0, 2),
            }
        )

        # 4. Community Bulletin & Radio (offline expense)
        if dt.day <= 7:
            expense_rows.append(
                {
                    "date": date_str,
                    "channel": "Community Radio & Print",
                    "vendor": "South Side Community Radio",
                    "description": "Bilingual youth program announcement",
                    "amount": 180.00,
                }
            )

        # 5. Parent & Donor Email
        email_spend = 15.00
        email_clicks = int(rng.uniform(50, 95))
        email_conv = int(email_clicks * rng.uniform(0.15, 0.25))
        campaign_rows.append(
            {
                "date": date_str,
                "channel": "Email Newsletter",
                "campaign_name": "Parent & Alumni Updates",
                "spend": email_spend,
                "impressions": 950,
                "clicks": email_clicks,
                "conversions": email_conv,
                "revenue": round(email_conv * 40.0, 2),
            }
        )

        for ch, conv_cnt in [
            ("Google Search", g_conv),
            ("Instagram Ads", ig_conv),
            ("Facebook Ads", fb_conv),
            ("Email Newsletter", email_conv),
        ]:
            for _ in range(conv_cnt):
                signup_counter += 1
                conversion_rows.append(
                    {
                        "date": date_str,
                        "order_or_signup_id": f"REG-{signup_counter}",
                        "value": 50.0,
                        "source_reported": ch,
                        "new_or_returning": rng.choice(["new", "returning"], p=[0.65, 0.35]),
                        "zip": rng.choice(["60609", "60623", "60608", "60616"]),
                    }
                )

    survey_rows = [
        {
            "response_date": fake.date_between(start_date="-1y", end_date="today").strftime("%Y-%m-%d"),
            "heard_about_us": rng.choice(
                ["Community Radio & Print", "Word of Mouth", "Google Search", "Email Newsletter", "Instagram Ads"],
                p=[0.32, 0.30, 0.20, 0.12, 0.06],
            ),
            "language": rng.choice(["Spanish", "English"], p=[0.52, 0.48]),
            "age_band": rng.choice(["18-24", "25-34", "35-44", "45-54", "55+"], p=[0.20, 0.25, 0.35, 0.15, 0.05]),
            "zip": rng.choice(["60609", "60623", "60608", "60616"], p=[0.45, 0.25, 0.20, 0.10]),
            "would_return": int(rng.choice([4, 5], p=[0.25, 0.75])),
        }
        for _ in range(200)
    ]

    pd.DataFrame(campaign_rows).to_csv(out / "demo_campaigns.csv", index=False)
    pd.DataFrame(expense_rows).to_csv(out / "demo_expenses.csv", index=False)
    pd.DataFrame(conversion_rows).to_csv(out / "demo_conversions.csv", index=False)
    pd.DataFrame(survey_rows).to_csv(out / "demo_survey.csv", index=False)


if __name__ == "__main__":
    create_upload_templates()
    generate_bakery_demo()
    generate_nonprofit_demo()
    print("Templates and both synthetic demo datasets generated successfully.")
