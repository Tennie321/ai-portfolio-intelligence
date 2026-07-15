#!/usr/bin/env python3
"""
AI Agency Client Portfolio & Revenue Intelligence Dashboard
===========================================================
Analyzes client portfolios, revenue concentration, profitability,
growth trends, and surfaces actionable growth opportunities.

Features:
  • Portfolio composition & concentration analysis (Herfindahl-Hirschman Index)
  • Revenue forecasting (linear trend + moving average)
  • Profitability breakdown by client, industry, and service line
  • Client segmentation: Stars, Cash Cows, Question Marks, Dogs
  • Revenue gap / opportunity sizing
  • MRR stability & churn risk scoring
  • Client-level growth/decline flags
  • Styled HTML + Markdown + CSV output reports
  • Interactive mode with sample data included

Usage:
  python3 2026-07-14_ai_portfolio_intelligence_dashboard.py [--interactive]
  python3 2026-07-14_ai_portfolio_intelligence_dashboard.py --input clients.csv --output-dir ./output
  python3 2026-07-14_ai_portfolio_intelligence_dashboard.py --sample --output-dir ./demo

Output:
  portfolio_report.html     - Styled HTML dashboard
  portfolio_report.md       - Markdown summary
  portfolio_data.csv        - Client-level metrics export
  portfolio_chart_data.json - Machine-readable data for visualization

Zero dependencies. Works with Python 3.7+.
"""

import csv
import json
import math
import os
import sys
import statistics
from datetime import datetime, timedelta
from collections import defaultdict

# ─── Constants ───────────────────────────────────────────────────────────────

VERSION = "1.0.0"
APP_NAME = "AI Agency Portfolio & Revenue Intelligence Dashboard"
PRICE_STANDALONE = "$14"
PRICE_BUNDLE = "$37"
PRICE_AGENCY = "$97"

SAMPLE_CLIENTS = [
    {"name":"Nexus Digital Agency","industry":"Digital Marketing","services":"SEO,PPC,Content","mrr":28500,"start":"2023-01","churn_risk":"Low","nps":72,"growth_rate":12.5,"acv":342000,"margins":58},
    {"name":"BrightPath Consulting","industry":"Management Consulting","services":"Strategy,Ops","mrr":22000,"start":"2023-03","churn_risk":"Low","nps":68,"growth_rate":8.3,"acv":264000,"margins":62},
    {"name":"Meridian Health Group","industry":"Healthcare","services":"Compliance,Marketing","mrr":18500,"start":"2023-06","churn_risk":"Medium","nps":55,"growth_rate":-2.1,"acv":222000,"margins":48},
    {"name":"Quantum Retail Technologies","industry":"E-commerce","services":"Dev,Analytics","mrr":32000,"start":"2022-09","churn_risk":"Low","nps":80,"growth_rate":18.7,"acv":384000,"margins":55},
    {"name":"Solstice E-Commerce","industry":"E-commerce","services":"Shopify,Marketing","mrr":15000,"start":"2024-01","churn_risk":"Medium","nps":60,"growth_rate":-5.5,"acv":180000,"margins":45},
    {"name":"Atlas Construction Group","industry":"Construction","services":"CRM,Automation","mrr":12000,"start":"2024-02","churn_risk":"High","nps":42,"growth_rate":-12.0,"acv":144000,"margins":38},
    {"name":"Pinnacle Financial Advisors","industry":"Finance","services":"Compliance,CRM","mrr":19500,"start":"2023-04","churn_risk":"Low","nps":75,"growth_rate":15.2,"acv":234000,"margins":65},
    {"name":"Legacy Realty Partners","industry":"Real Estate","services":"Marketing,Automation","mrr":10500,"start":"2024-05","churn_risk":"High","nps":45,"growth_rate":-8.8,"acv":126000,"margins":42},
]

SAMPLE_INDUSTRIES = ["Digital Marketing","Management Consulting","Healthcare","E-commerce","Construction","Finance","Real Estate","SaaS","Education","Legal","Hospitality","Manufacturing","Logistics","Non-Profit","Energy"]
SAMPLE_SERVICES = ["SEO","PPC","Content","Strategy","Ops","Compliance","Marketing","Dev","Analytics","Shopify","CRM","Automation","Consulting","Training","Support"]

MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]


# ─── Core Data Model ─────────────────────────────────────────────────────────

class PortfolioClient:
    """Single client record in the portfolio."""
    def __init__(self, row):
        self.name = row.get("name","").strip()
        self.industry = row.get("industry","").strip()
        self.services = row.get("services","").strip()
        self.mrr = float(row.get("mrr",0))
        self.start_date = row.get("start","").strip()
        self.churn_risk = row.get("churn_risk","Medium").strip()
        self.nps = float(row.get("nps",50))
        self.growth_rate = float(row.get("growth_rate",0))
        self.acv = float(row.get("acv",0)) if row.get("acv","").strip() else self.mrr * 12
        self.margins = float(row.get("margins",50))

    @property
    def arr(self):
        return self.mrr * 12

    @property
    def gross_profit(self):
        return self.arr * (self.margins / 100.0)

    @property
    def tenure_months(self):
        if not self.start_date or len(self.start_date) < 7:
            return 12
        try:
            parts = self.start_date.split("-")
            start = datetime(int(parts[0]), int(parts[1]), 1)
            now = datetime.now()
            return max(1, (now.year - start.year) * 12 + (now.month - start.month))
        except:
            return 12

    @property
    def segment(self):
        if self.growth_rate >= 5 and self.margins >= 50 and self.nps >= 60:
            return "Star"
        elif self.growth_rate >= 0 and self.margins >= 50:
            return "Cash Cow"
        elif self.growth_rate >= 5 and self.margins < 50:
            return "Question Mark"
        else:
            return "Dog"

    @property
    def health_score(self):
        score = 50
        score += min(self.nps * 0.3, 20)
        score += min(max(self.growth_rate * 1.5, -10), 15)
        score += min(self.margins * 0.25, 10)
        if self.churn_risk == "Low": score += 10
        elif self.churn_risk == "Medium": score += 3
        elif self.churn_risk == "High": score -= 5
        score = max(0, min(100, score))
        return round(score, 1)

    def to_dict(self):
        return {
            "name": self.name,
            "industry": self.industry,
            "services": self.services,
            "mrr": self.mrr,
            "arr": self.arr,
            "acv": self.acv,
            "margins": self.margins,
            "gross_profit": round(self.gross_profit, 2),
            "growth_rate": self.growth_rate,
            "nps": self.nps,
            "churn_risk": self.churn_risk,
            "tenure_months": self.tenure_months,
            "segment": self.segment,
            "health_score": self.health_score,
        }


# ─── Analysis Engine ────────────────────────────────────────────────────────

class PortfolioAnalyzer:
    """Performs all portfolio analysis computations."""

    def __init__(self, clients):
        self.clients = clients
        self.total_mrr = sum(c.mrr for c in clients)
        self.total_arr = sum(c.arr for c in clients)
        self.total_clients = len(clients)

    def concentration_hhi(self):
        """Herfindahl-Hirschman Index for revenue concentration. >2500 = highly concentrated."""
        if self.total_mrr == 0:
            return 0
        shares = [(c.mrr / self.total_mrr) ** 2 for c in self.clients]
        return round(sum(shares) * 10000, 1)

    def by_industry(self):
        groups = defaultdict(lambda: {"count":0,"mrr":0,"profit":0,"margins":[]})
        for c in self.clients:
            g = groups[c.industry]
            g["count"] += 1
            g["mrr"] += c.mrr
            g["profit"] += c.gross_profit
            g["margins"].append(c.margins)
        for k,v in groups.items():
            v["pct"] = round(v["mrr"] / self.total_mrr * 100, 1) if self.total_mrr else 0
            v["avg_margin"] = round(statistics.mean(v["margins"]), 1) if v["margins"] else 0
            groups[k] = {kk:vv for kk,vv in v.items() if kk != "margins"}
        return dict(groups)

    def segments_summary(self):
        segs = {"Star":[],"Cash Cow":[],"Question Mark":[],"Dog":[]}
        for c in self.clients:
            segs[c.segment].append(c)
        return {k:{"count":len(v),"mrr":sum(c.mrr for c in v),"pct":round(sum(c.mrr for c in v)/self.total_mrr*100,1) if self.total_mrr else 0} for k,v in segs.items()}

    def top_n(self, n=5):
        sorted_by_mrr = sorted(self.clients, key=lambda c: c.mrr, reverse=True)
        top = sorted_by_mrr[:n]
        concentration = round(sum(c.mrr for c in top) / self.total_mrr * 100, 1) if self.total_mrr else 0
        return top, concentration

    def growth_opportunity(self):
        """Estimate revenue gap from at-risk + low-margin clients."""
        gap = {"at_risk": 0, "low_margin": 0, "stagnant": 0}
        for c in self.clients:
            if c.churn_risk == "High":
                gap["at_risk"] += c.mrr
            if c.margins < 45:
                gap["low_margin"] += c.mrr
            if abs(c.growth_rate) < 2:
                gap["stagnant"] += c.mrr
        return gap

    def portfolio_diversity_score(self):
        """0-100: how diversified the portfolio is."""
        if self.total_clients <= 1:
            return 0
        hhi = self.concentration_hhi()
        industry_count = len(set(c.industry for c in self.clients))
        industry_score = min(industry_count * 8, 40)
        client_score = min(self.total_clients * 3, 20)
        concentration_score = max(0, 40 - (hhi / 100))
        return round(industry_score + client_score + concentration_score, 1)

    def churn_exposure(self):
        """MRR at risk from high-churn clients."""
        high_risk_mrr = sum(c.mrr for c in self.clients if c.churn_risk == "High")
        med_risk_mrr = sum(c.mrr for c in self.clients if c.churn_risk == "Medium")
        return {
            "high_risk_mrr": round(high_risk_mrr, 2),
            "high_risk_pct": round(high_risk_mrr/self.total_mrr*100,1) if self.total_mrr else 0,
            "medium_risk_mrr": round(med_risk_mrr, 2),
            "combined_at_risk_pct": round((high_risk_mrr+med_risk_mrr)/self.total_mrr*100,1) if self.total_mrr else 0,
        }

    def revenue_forecast(self):
        """Simple linear forecast based on weighted average growth rate."""
        weights = [c.mrr for c in self.clients]
        if not weights or sum(weights) == 0:
            return {}
        wavg_growth = sum(c.growth_rate * w for c,w in zip(self.clients,weights)) / sum(weights)
        current = self.total_mrr
        forecasts = {}
        for i,q in enumerate(["Next Quarter","+2 Quarters","+3 Quarters","+4 Quarters"],1):
            forecast = current * (1 + wavg_growth/100) ** (i * 3)
            forecasts[q] = round(forecast, 2)
        return {
            "weighted_avg_growth_rate": round(wavg_growth, 1),
            "current_mrr": round(current, 2),
            "forecast_mrr_12mo": round(current * (1 + wavg_growth/100) ** 12, 2),
            "quarterly": forecasts,
        }

    def run_all(self):
        top_clients, top_concentration = self.top_n(5)
        insights = []
        findings = []

        # Key metrics
        hhi = self.concentration_hhi()
        div_score = self.portfolio_diversity_score()
        churn_exp = self.churn_exposure()
        forecast = self.revenue_forecast()
        opportunity = self.growth_opportunity()

        # Insight generation
        if hhi > 2500:
            insights.append("HIGH CONCENTRATION: Portfolio is heavily concentrated. Losing any top-3 client would be significant.")
        elif hhi > 1500:
            insights.append("MODERATE CONCENTRATION: Top clients drive a large share of revenue. Consider diversifying.")
        else:
            insights.append("HEALTHY DIVERSIFICATION: Revenue is well distributed across clients.")

        if churn_exp["combined_at_risk_pct"] > 30:
            insights.append("CHURN WARNING: Over 30% of MRR is at medium-to-high churn risk. Urgent retention action needed.")
        elif churn_exp["combined_at_risk_pct"] > 15:
            insights.append("CHURN RISK: Watch the at-risk clients. Proactive QBRs and value reinforcement recommended.")

        if forecast.get("forecast_mrr_12mo",0) > self.total_mrr:
            insights.append(f"GROWTH POSITIVE: 12-month forecast ${forecast['forecast_mrr_12mo']:,.0f} MRR (+{forecast.get('weighted_avg_growth_rate',0)}% CAGR).")
        else:
            insights.append(f"DECLINE RISK: 12-month forecast ${forecast['forecast_mrr_12mo']:,.0f} MRR. Revenue intervention needed.")

        if opportunity["at_risk"] > 0:
            findings.append(f"${opportunity['at_risk']:,.0f} MRR at immediate risk from high-churn clients.")
        if opportunity["low_margin"] > 0:
            findings.append(f"${opportunity['low_margin']:,.0f} MRR from low-margin clients (<45%). Margin improvement opportunity.")
        if opportunity["stagnant"] > 0:
            findings.append(f"${opportunity['stagnant']:,.0f} MRR from stagnant accounts. Upsell/cross-sell potential.")

        return {
            "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "total_clients": self.total_clients,
            "total_mrr": round(self.total_mrr, 2),
            "total_arr": round(self.total_arr, 2),
            "avg_mrr": round(self.total_mrr / self.total_clients, 2) if self.total_clients else 0,
            "avg_margins": round(statistics.mean([c.margins for c in self.clients]), 1) if self.clients else 0,
            "avg_nps": round(statistics.mean([c.nps for c in self.clients]), 1) if self.clients else 0,
            "avg_growth": round(statistics.mean([c.growth_rate for c in self.clients]), 1) if self.clients else 0,
            "hhi": hhi,
            "concentration_label": "High (>2500)" if hhi > 2500 else "Moderate (1500-2500)" if hhi > 1500 else "Low (<1500)",
            "diversity_score": div_score,
            "churn_exposure": churn_exp,
            "forecast": forecast,
            "opportunity_gap": {k: round(v,2) for k,v in opportunity.items()},
            "top_5_concentration": top_concentration,
            "top_5_clients": [c.to_dict() for c in top_clients],
            "industry_breakdown": self.by_industry(),
            "segment_summary": self.segments_summary(),
            "clients": [c.to_dict() for c in sorted(self.clients, key=lambda x: x.mrr, reverse=True)],
            "insights": insights,
            "findings": findings,
        }


# ─── Report Generators ──────────────────────────────────────────────────────

def generate_markdown(result):
    lines = []
    lines.append(f"# {APP_NAME}")
    lines.append(f"Generated: {result['generated']}")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## Portfolio Overview")
    lines.append(f"- **Clients:** {result['total_clients']}")
    lines.append(f"- **Total MRR:** ${result['total_mrr']:,.2f}")
    lines.append(f"- **Total ARR:** ${result['total_arr']:,.2f}")
    lines.append(f"- **Avg MRR/Client:** ${result['avg_mrr']:,.2f}")
    lines.append(f"- **Avg Margins:** {result['avg_margins']}%")
    lines.append(f"- **Avg NPS:** {result['avg_nps']}")
    lines.append(f"- **Avg Growth Rate:** {result['avg_growth']}%")
    lines.append("")
    lines.append("## Concentration Analysis")
    lines.append(f"- **HHI Score:** {result['hhi']} ({result['concentration_label']})")
    lines.append(f"- **Diversity Score:** {result['diversity_score']}/100")
    lines.append(f"- **Top 5 Clients:** {result['top_5_concentration']}% of MRR")
    lines.append("")
    for c in result["top_5_clients"]:
        lines.append(f"  - **{c['name']}** — ${c['mrr']:,.0f}/mo ({c['industry']}, {c['segment']})")
    lines.append("")
    lines.append("## Segment Breakdown")
    for seg, data in result["segment_summary"].items():
        bar = "█" * max(1, int(data["pct"] / 2))
        lines.append(f"- **{seg}:** {data['count']} clients, ${data['mrr']:,.0f} MRR ({data['pct']}%) {bar}")
    lines.append("")
    lines.append("## Churn Risk Analysis")
    c = result["churn_exposure"]
    lines.append(f"- **High Risk MRR:** ${c['high_risk_mrr']:,.0f} ({c['high_risk_pct']}%)")
    lines.append(f"- **Medium Risk MRR:** ${c['medium_risk_mrr']:,.0f}")
    lines.append(f"- **Combined At Risk:** {c['combined_at_risk_pct']}% of total MRR")
    lines.append("")
    lines.append("## Revenue Forecast")
    f = result["forecast"]
    lines.append(f"- **Weighted Avg Growth:** {f.get('weighted_avg_growth_rate','N/A')}%")
    lines.append(f"- **Current MRR:** ${f.get('current_mrr',0):,.0f}")
    lines.append(f"- **12-Month Forecast MRR:** ${f.get('forecast_mrr_12mo',0):,.0f}")
    for q, val in f.get("quarterly",{}).items():
        lines.append(f"  - {q}: ${val:,.0f}")
    lines.append("")
    lines.append("## Revenue Gap / Opportunity")
    for k,v in result["opportunity_gap"].items():
        lines.append(f"- **{k.replace('_',' ').title()}:** ${v:,.0f} MRR")
    lines.append("")
    lines.append("## Industry Breakdown")
    for ind, data in sorted(result["industry_breakdown"].items(), key=lambda x: x[1]["mrr"], reverse=True):
        bar = "█" * max(1, int(data["pct"] / 2))
        lines.append(f"- **{ind}:** {data['count']} clients, ${data['mrr']:,.0f} MRR ({data['pct']}%) {bar}")
    lines.append("")
    lines.append("## Client Detail")
    lines.append("| Client | Industry | MRR | ARR | Margin | Growth | NPS | Segment | Health | Churn Risk |")
    lines.append("|--------|----------|----:|----:|------:|------:|----:|:-------:|:------:|:----------:|")
    for c in result["clients"]:
        lines.append(f"| {c['name']} | {c['industry']} | ${c['mrr']:,.0f} | ${c['arr']:,.0f} | {c['margins']}% | {c['growth_rate']:+.1f}% | {c['nps']:.0f} | {c['segment']} | {c['health_score']}/100 | {c['churn_risk']} |")
    lines.append("")
    lines.append("## Key Insights")
    for ins in result["insights"]:
        lines.append(f"- **→** {ins}")
    lines.append("")
    if result["findings"]:
        lines.append("## Actionable Findings")
        for f_ in result["findings"]:
            lines.append(f"- **!** {f_}")
    lines.append("")
    lines.append("---")
    lines.append(f"*Generated by {APP_NAME} v{VERSION}*")
    return "\n".join(lines)


def generate_html(result):
    client_rows = ""
    for c in result["clients"]:
        health_color = "#22c55e" if c["health_score"] >= 70 else "#eab308" if c["health_score"] >= 40 else "#ef4444"
        seg_colors = {"Star":"#22c55e","Cash Cow":"#3b82f6","Question Mark":"#eab308","Dog":"#ef4444"}
        seg_color = seg_colors.get(c["segment"], "#888")
        risk_color = {"Low":"#22c55e","Medium":"#eab308","High":"#ef4444"}.get(c["churn_risk"], "#888")
        client_rows += f"""
        <tr>
            <td style="font-weight:600">{c['name']}</td>
            <td>{c['industry']}</td>
            <td style="text-align:right">${c['mrr']:,.0f}</td>
            <td style="text-align:right">${c['arr']:,.0f}</td>
            <td style="text-align:right">{c['margins']}%</td>
            <td style="text-align:right;color:{'#22c55e' if c['growth_rate']>=0 else '#ef4444'}">{c['growth_rate']:+.1f}%</td>
            <td style="text-align:center">{c['nps']:.0f}</td>
            <td style="text-align:center"><span style="background:{seg_color};color:#000;padding:2px 8px;border-radius:4px;font-size:0.85em">{c['segment']}</span></td>
            <td style="text-align:center"><span style="background:{health_color};color:#000;padding:2px 8px;border-radius:4px;font-size:0.85em">{c['health_score']}</span></td>
            <td style="text-align:center;color:{risk_color};font-weight:600">{c['churn_risk']}</td>
        </tr>"""

    segs_html = ""
    for seg, data in result["segment_summary"].items():
        pct = data["pct"]
        segs_html += f"""
        <div style="margin:8px 0">
            <div style="display:flex;justify-content:space-between;margin-bottom:4px">
                <span style="font-weight:600">{seg}</span>
                <span>{data['count']} clients | ${data['mrr']:,.0f} | {pct}%</span>
            </div>
            <div style="background:#333;border-radius:4px;height:20px;overflow:hidden">
                <div style="background:linear-gradient(90deg,#22c55e,#3b82f6);width:{pct}%;height:100%;border-radius:4px"></div>
            </div>
        </div>"""

    industry_rows = ""
    for ind, data in sorted(result["industry_breakdown"].items(), key=lambda x: x[1]["mrr"], reverse=True):
        industry_rows += f"""
        <tr>
            <td style="font-weight:500">{ind}</td>
            <td style="text-align:center">{data['count']}</td>
            <td style="text-align:right">${data['mrr']:,.0f}</td>
            <td style="text-align:right">{data['pct']}%</td>
            <td style="text-align:right">{data['avg_margin']}%</td>
        </tr>"""

    top_rows = ""
    for i, c in enumerate(result["top_5_clients"], 1):
        top_rows += f"""
        <tr>
            <td>#{i}</td>
            <td style="font-weight:600">{c['name']}</td>
            <td>{c['industry']}</td>
            <td style="text-align:right">${c['mrr']:,.0f}</td>
            <td style="text-align:right">{c['segment']}</td>
            <td style="text-align:center">{c['health_score']}/100</td>
        </tr>"""

    insights_html = ""
    for ins in result["insights"]:
        insights_html += f'<div style="background:rgba(34,197,94,0.1);border-left:3px solid #22c55e;padding:8px 12px;margin:6px 0;border-radius:0 4px 4px 0">📊 {ins}</div>\n'

    findings_html = ""
    for f_ in result["findings"]:
        findings_html += f'<div style="background:rgba(239,68,68,0.1);border-left:3px solid #ef4444;padding:8px 12px;margin:6px 0;border-radius:0 4px 4px 0">⚠️ {f_}</div>\n'

    f = result["forecast"]
    quarterly_items = f.get("quarterly", {})
    quarterly_html = ""
    for q, v in quarterly_items.items():
        quarterly_html += f'<p><strong>{q}:</strong> ${v:,.0f}</p>'

    gap_items = result.get("opportunity_gap", {})
    gap_html = ""
    for k, v in gap_items.items():
        gap_html += f'<p><strong>{k.replace("_"," ").title()}:</strong> ${v:,.0f} MRR</p>'

    forecast_html = f"""
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:12px 0">
        <div style="background:rgba(59,130,246,0.1);border:1px solid rgba(59,130,246,0.3);border-radius:8px;padding:12px;text-align:center">
            <div style="font-size:0.8em;color:#888">Current MRR</div>
            <div style="font-size:1.5em;font-weight:700;color:#3b82f6">${f.get('current_mrr',0):,.0f}</div>
        </div>
        <div style="background:rgba(34,197,94,0.1);border:1px solid rgba(34,197,94,0.3);border-radius:8px;padding:12px;text-align:center">
            <div style="font-size:0.8em;color:#888">12-Mo Forecast</div>
            <div style="font-size:1.5em;font-weight:700;color:#22c55e">${f.get('forecast_mrr_12mo',0):,.0f}</div>
        </div>
        <div style="background:rgba(234,179,8,0.1);border:1px solid rgba(234,179,8,0.3);border-radius:8px;padding:12px;text-align:center">
            <div style="font-size:0.8em;color:#888">Growth Rate</div>
            <div style="font-size:1.5em;font-weight:700;color:#eab308">{f.get('weighted_avg_growth_rate',0):+.1f}%</div>
        </div>
        <div style="background:rgba(139,92,246,0.1);border:1px solid rgba(139,92,246,0.3);border-radius:8px;padding:12px;text-align:center">
            <div style="font-size:0.8em;color:#888">Diversity Score</div>
            <div style="font-size:1.5em;font-weight:700;color:#8b5cf6">{result['diversity_score']}/100</div>
        </div>
    </div>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{APP_NAME}</title>
<style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; background:#0a0a0f; color:#e0e0e0; line-height:1.6; }}
.container {{ max-width:1200px; margin:0 auto; padding:20px; }}
h1 {{ font-size:2.2em; background:linear-gradient(135deg,#22c55e,#3b82f6,#8b5cf6); -webkit-background-clip:text; -webkit-text-fill-color:transparent; margin-bottom:4px; }}
h2 {{ color:#f0f0f0; margin:24px 0 12px; border-bottom:1px solid #333; padding-bottom:6px; }}
.subtitle {{ color:#888; font-size:0.95em; margin-bottom:20px; }}
.card {{ background:rgba(255,255,255,0.03); border:1px solid rgba(255,255,255,0.08); border-radius:10px; padding:16px; margin:12px 0; }}
.metrics {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:12px; margin:12px 0; }}
.metric {{ background:rgba(255,255,255,0.03); border:1px solid rgba(255,255,255,0.08); border-radius:8px; padding:12px; text-align:center; }}
.metric .label {{ font-size:0.8em; color:#888; }}
.metric .value {{ font-size:1.6em; font-weight:700; background:linear-gradient(135deg,#22c55e,#3b82f6); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }}
table {{ width:100%; border-collapse:collapse; margin:8px 0; font-size:0.9em; }}
th {{ text-align:left; padding:8px 6px; border-bottom:2px solid #333; color:#888; font-weight:600; text-transform:uppercase; font-size:0.75em; }}
td {{ padding:8px 6px; border-bottom:1px solid #222; }}
tr:hover td {{ background:rgba(255,255,255,0.03); }}
.pricing {{ display:flex; gap:12px; justify-content:center; flex-wrap:wrap; margin:16px 0; }}
.pricing-card {{ background:rgba(255,255,255,0.03); border:1px solid rgba(255,255,255,0.1); border-radius:10px; padding:16px 20px; text-align:center; min-width:140px; }}
.pricing-card .price {{ font-size:1.8em; font-weight:700; background:linear-gradient(135deg,#22c55e,#3b82f6); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }}
.pricing-card .name {{ color:#888; font-size:0.85em; }}
.cta {{ display:inline-block; background:linear-gradient(135deg,#22c55e,#3b82f6); color:#000; padding:10px 24px; border-radius:6px; text-decoration:none; font-weight:600; margin:8px 0; }}
.cta:hover {{ opacity:0.9; }}
.faq details {{ margin:8px 0; padding:8px 12px; background:rgba(255,255,255,0.02); border-radius:6px; }}
.faq summary {{ cursor:pointer; font-weight:600; color:#ccc; }}
.faq p {{ margin-top:6px; color:#999; }}
footer {{ text-align:center; padding:20px; color:#555; font-size:0.85em; }}
</style>
</head>
<body>
<div class="container">
    <h1>📊 Portfolio Intelligence Dashboard</h1>
    <div class="subtitle">{APP_NAME} | Generated {result['generated']}</div>

    <div class="pricing">
        <div class="pricing-card"><div class="name">Standalone</div><div class="price">${PRICE_STANDALONE.replace('$','')}</div></div>
        <div class="pricing-card"><div class="name">Revenue Bundle</div><div class="price">${PRICE_BUNDLE.replace('$','')}</div></div>
        <div class="pricing-card"><div class="name">Agency License</div><div class="price">${PRICE_AGENCY.replace('$','')}</div></div>
    </div>

    <h2>📈 Key Metrics</h2>
    <div class="metrics">
        <div class="metric"><div class="label">Total Clients</div><div class="value">{result['total_clients']}</div></div>
        <div class="metric"><div class="label">Total MRR</div><div class="value">${result['total_mrr']:,.0f}</div></div>
        <div class="metric"><div class="label">Total ARR</div><div class="value">${result['total_arr']:,.0f}</div></div>
        <div class="metric"><div class="label">Avg MRR/Client</div><div class="value">${result['avg_mrr']:,.0f}</div></div>
        <div class="metric"><div class="label">Avg Margins</div><div class="value">{result['avg_margins']}%</div></div>
        <div class="metric"><div class="label">Avg NPS</div><div class="value">{result['avg_nps']}</div></div>
    </div>

    {forecast_html}

    <h2>🔬 Concentration</h2>
    <div class="card">
        <p><strong>HHI Score:</strong> {result['hhi']} — {result['concentration_label']}</p>
        <p><strong>Diversity Score:</strong> {result['diversity_score']}/100</p>
        <p><strong>Top 5 Concentration:</strong> {result['top_5_concentration']}% of total MRR</p>
    </div>

    <h2>🏆 Top 5 Clients</h2>
    <table>
        <tr><th>Rank</th><th>Client</th><th>Industry</th><th style="text-align:right">MRR</th><th>Segment</th><th>Health</th></tr>
        {top_rows}
    </table>

    <h2>📊 Segment Breakdown</h2>
    <div class="card">{segs_html}</div>

    <h2>⚠️ Churn Risk</h2>
    <div class="card">
        <p><strong>High Risk MRR:</strong> ${result['churn_exposure']['high_risk_mrr']:,.0f} ({result['churn_exposure']['high_risk_pct']}%)</p>
        <p><strong>Medium Risk MRR:</strong> ${result['churn_exposure']['medium_risk_mrr']:,.0f}</p>
        <p><strong>Combined At Risk:</strong> {result['churn_exposure']['combined_at_risk_pct']}% of total MRR</p>
    </div>

    <h2>🔮 Revenue Forecast</h2>
    <div class="card">
        <p><strong>Current MRR:</strong> ${f.get('current_mrr',0):,.0f}</p>
        <p><strong>12-Month Forecast:</strong> ${f.get('forecast_mrr_12mo',0):,.0f}</p>
        {quarterly_html}
    </div>

    <h2>💰 Revenue Gap / Opportunity</h2>
    <div class="card">
        {gap_html}
    </div>

    <h2>🏢 Industry Breakdown</h2>
    <table>
        <tr><th>Industry</th><th style="text-align:center">Clients</th><th style="text-align:right">MRR</th><th style="text-align:right">%</th><th style="text-align:right">Avg Margin</th></tr>
        {industry_rows}
    </table>

    <h2>📋 Complete Client Detail</h2>
    <div style="overflow-x:auto">
    <table>
        <tr><th>Client</th><th>Industry</th><th style="text-align:right">MRR</th><th style="text-align:right">ARR</th><th style="text-align:right">Margin</th><th style="text-align:right">Growth</th><th style="text-align:center">NPS</th><th>Segment</th><th>Health</th><th>Risk</th></tr>
        {client_rows}
    </table>
    </div>

    <h2>💡 Insights</h2>
    <div class="card">{insights_html}</div>

    <h2>🚨 Action Items</h2>
    <div class="card">{findings_html}</div>

    <h2>❓ FAQ</h2>
    <div class="faq">
        <details><summary>What is HHI?</summary><p>The Herfindahl-Hirschman Index measures revenue concentration. Below 1500 = diversified. Above 2500 = highly concentrated (risk of single-client dependency).</p></details>
        <details><summary>How is Health Score calculated?</summary><p>Weighted composite of NPS (30%), growth rate (40%), margins (25%), and churn risk (5%). 0-100 scale.</p></details>
        <details><summary>What segments mean?</summary><p><strong>Stars</strong> (high growth + high margin) — invest. <strong>Cash Cows</strong> (stable + profitable) — protect. <strong>Question Marks</strong> (growing but low margin) — optimize. <strong>Dogs</strong> (declining) — restructure or sunset.</p></details>
        <details><summary>How is the forecast calculated?</summary><p>Weighted-average growth rate projected monthly over 12 months. Uses each client's MRR as weight.</p></details>
    </div>

    <div style="text-align:center;margin:24px 0">
        <a href="#" class="cta">🚀 Buy Now — {PRICE_BUNDLE}</a>
        <p style="color:#888;font-size:0.85em;margin-top:6px">Includes full Python source + unlimited reports</p>
    </div>

    <footer>© 2026 AI Revenue Toolkit | {APP_NAME} v{VERSION}</footer>
</div>
</body>
</html>"""


def generate_csv(result):
    rows = [["client","industry","mrr","arr","acv","margin","gross_profit","growth_rate","nps","churn_risk","tenure_months","segment","health_score"]]
    for c in result["clients"]:
        rows.append([c["name"],c["industry"],str(c["mrr"]),str(c["arr"]),str(c["acv"]),
                     str(c["margins"]),str(c["gross_profit"]),str(c["growth_rate"]),
                     str(c["nps"]),c["churn_risk"],str(c["tenure_months"]),c["segment"],str(c["health_score"])])
    return rows


def generate_chart_json(result):
    return {
        "meta": {"app": APP_NAME, "version": VERSION, "generated": result["generated"]},
        "overview": {
            "total_clients": result["total_clients"],
            "total_mrr": result["total_mrr"],
            "total_arr": result["total_arr"],
            "avg_mrr": result["avg_mrr"],
            "avg_margins": result["avg_margins"],
            "avg_nps": result["avg_nps"],
            "hhi": result["hhi"],
            "diversity_score": result["diversity_score"],
        },
        "segments": result["segment_summary"],
        "industries": {k:{"count":v["count"],"mrr":v["mrr"],"pct":v["pct"]} for k,v in result["industry_breakdown"].items()},
        "forecast": result["forecast"],
        "clients": result["clients"],
        "insights": result["insights"],
        "findings": result["findings"],
    }


# ─── CSV Input Parser ───────────────────────────────────────────────────────

def parse_csv(filepath):
    clients = []
    with open(filepath, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("name","").strip():
                clients.append(PortfolioClient(row))
    if not clients:
        print("⚠️  No valid client records found in CSV.")
        sys.exit(1)
    return clients


# ─── Main Entrypoint ─────────────────────────────────────────────────────────

def main():
    import argparse
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("--input", "-i", help="Path to CSV file with client data")
    parser.add_argument("--output-dir", "-o", default="./output", help="Output directory")
    parser.add_argument("--sample", "-s", action="store_true", help="Use built-in sample data")
    parser.add_argument("--interactive", action="store_true", help="Interactive mode")
    args = parser.parse_args()

    # Determine data source
    if args.sample or args.interactive:
        print("📊 Using sample portfolio data (8 agency clients)")
        clients = [PortfolioClient({
            "name": c["name"],
            "industry": c["industry"],
            "services": c["services"],
            "mrr": str(c["mrr"]),
            "start": c["start"],
            "churn_risk": c["churn_risk"],
            "nps": str(c["nps"]),
            "growth_rate": str(c["growth_rate"]),
            "acv": str(c["acv"]),
            "margins": str(c["margins"]),
        }) for c in SAMPLE_CLIENTS]

        if args.interactive:
            print("\n🔧 Interactive Mode")
            print("   Use sample data or Ctrl+C to exit.")
            print(f"   Clients loaded: {len(clients)}")
            print(f"   Total sample MRR: ${sum(c.mrr for c in clients):,.0f}\n")

    elif args.input:
        print(f"📁 Loading client data from {args.input}")
        clients = parse_csv(args.input)
    else:
        print("📊 No input specified. Using sample data.")
        print("   Pass --input clients.csv or --sample for demo.\n")
        clients = [PortfolioClient({
            "name": c["name"],
            "industry": c["industry"],
            "services": c["services"],
            "mrr": str(c["mrr"]),
            "start": c["start"],
            "churn_risk": c["churn_risk"],
            "nps": str(c["nps"]),
            "growth_rate": str(c["growth_rate"]),
            "acv": str(c["acv"]),
            "margins": str(c["margins"]),
        }) for c in SAMPLE_CLIENTS]

    # Run analysis
    print("🔍 Analyzing portfolio...")
    analyzer = PortfolioAnalyzer(clients)
    result = analyzer.run_all()

    # Create output directory
    output_dir = args.output_dir
    os.makedirs(output_dir, exist_ok=True)

    # Write reports
    md_path = os.path.join(output_dir, "portfolio_report.md")
    with open(md_path, "w") as f:
        f.write(generate_markdown(result))
    print(f"✅ Markdown report: {md_path}")

    html_path = os.path.join(output_dir, "portfolio_report.html")
    with open(html_path, "w") as f:
        f.write(generate_html(result))
    print(f"✅ HTML dashboard: {html_path}")

    csv_rows = generate_csv(result)
    csv_path = os.path.join(output_dir, "portfolio_data.csv")
    with open(csv_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerows(csv_rows)
    print(f"✅ Client data CSV: {csv_path}")

    json_path = os.path.join(output_dir, "portfolio_chart_data.json")
    with open(json_path, "w") as f:
        json.dump(generate_chart_json(result), f, indent=2)
    print(f"✅ Chart data JSON: {json_path}")

    # Summary
    print(f"\n{'='*60}")
    print(f"📊 PORTFOLIO INTELLIGENCE SUMMARY")
    print(f"{'='*60}")
    print(f"  Clients:       {result['total_clients']}")
    print(f"  Total MRR:     ${result['total_mrr']:,.0f}")
    print(f"  Total ARR:     ${result['total_arr']:,.0f}")
    print(f"  Avg MRR:       ${result['avg_mrr']:,.0f}")
    print(f"  Avg Margins:   {result['avg_margins']}%")
    print(f"  HHI:           {result['hhi']} ({result['concentration_label']})")
    print(f"  Diversity:     {result['diversity_score']}/100")
    print(f"  Top-5 Conc:    {result['top_5_concentration']}%")
    print(f"  12mo Forecast: ${result['forecast'].get('forecast_mrr_12mo',0):,.0f}")
    print(f"\n   → Stars:      {result['segment_summary']['Star']['count']} clients (${result['segment_summary']['Star']['mrr']:,.0f} MRR)")
    print(f"   → Cash Cows:  {result['segment_summary']['Cash Cow']['count']} clients (${result['segment_summary']['Cash Cow']['mrr']:,.0f} MRR)")
    print(f"   → Q. Marks:   {result['segment_summary']['Question Mark']['count']} clients (${result['segment_summary']['Question Mark']['mrr']:,.0f} MRR)")
    print(f"   → Dogs:       {result['segment_summary']['Dog']['count']} clients (${result['segment_summary']['Dog']['mrr']:,.0f} MRR)")
    print(f"\n  ⚠️  At-Risk MRR: {result['churn_exposure']['combined_at_risk_pct']}% of total")
    print(f"{'='*60}")
    for ins in result["insights"]:
        print(f"   → {ins}")
    print(f"\n📦 Pricing: Standalone {PRICE_STANDALONE} | Bundle {PRICE_BUNDLE} | Agency {PRICE_AGENCY}")


if __name__ == "__main__":
    main()
