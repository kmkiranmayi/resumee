"""Premium SaaS UI components, custom CSS, SVG score gauges, and Plotly visualizations."""

from __future__ import annotations

import html
from typing import Dict, List

import plotly.graph_objects as go
import streamlit as st

from src.models import CareerMatch, ScoreReport, SkillEvidence


def inject_custom_css() -> None:
    """Apply cohesive navy/white/charcoal/indigo SaaS styling across the app."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: #0F172A;
        }

        .stApp {
            background: linear-gradient(180deg, #F8FAFC 0%, #F1F5F9 100%);
        }

        /* Sidebar Navy Theme */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0F172A 0%, #1E293B 100%);
            border-right: 1px solid rgba(148, 163, 184, 0.16);
        }
        section[data-testid="stSidebar"] * {
            color: #E2E8F0 !important;
        }
        section[data-testid="stSidebar"] .stRadio > div {
            gap: 0.3rem;
        }
        section[data-testid="stSidebar"] .stRadio label {
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid rgba(148, 163, 184, 0.14);
            border-radius: 10px;
            padding: 0.45rem 0.75rem;
            transition: all 0.18s ease;
            cursor: pointer;
        }
        section[data-testid="stSidebar"] .stRadio label:hover {
            background: rgba(37, 99, 235, 0.22);
            border-color: rgba(96, 165, 250, 0.45);
        }
        section[data-testid="stSidebar"] div[role="radiogroup"] label[data-checked="true"],
        section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
            background: linear-gradient(135deg, #2563EB 0%, #4F46E5 100%) !important;
            border-color: #60A5FA !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
            box-shadow: 0 4px 12px rgba(37, 99, 235, 0.35);
        }
        section[data-testid="stSidebar"] div[role="radiogroup"] input {
            display: none;
        }

        /* Hide default Streamlit chrome clutter */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        header[data-testid="stHeader"] {
            background: rgba(248, 250, 252, 0.85);
            backdrop-filter: blur(8px);
        }

        /* Hero Banner */
        .hero-banner {
            background: linear-gradient(135deg, #0F172A 0%, #1E293B 58%, #312E81 100%);
            color: #FFFFFF;
            padding: 1.65rem 1.85rem;
            border-radius: 16px;
            box-shadow: 0 10px 28px rgba(15, 23, 42, 0.14);
            margin-bottom: 1.25rem;
            border: 1px solid rgba(99, 102, 241, 0.25);
        }
        .hero-badge {
            display: inline-block;
            background: rgba(59, 130, 246, 0.22);
            color: #93C5FD;
            border: 1px solid rgba(147, 197, 253, 0.35);
            padding: 0.2rem 0.65rem;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 600;
            letter-spacing: 0.03em;
            margin-bottom: 0.55rem;
        }
        .hero-title {
            font-size: 1.7rem;
            font-weight: 800;
            margin: 0 0 0.35rem 0;
            letter-spacing: -0.02em;
            color: #FFFFFF;
        }
        .hero-sub {
            font-size: 0.96rem;
            color: #CBD5E1;
            margin: 0;
            line-height: 1.5;
        }

        /* SaaS Cards */
        .saas-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 14px;
            padding: 1.15rem 1.25rem;
            box-shadow: 0 3px 12px rgba(15, 23, 42, 0.05);
            margin-bottom: 0.9rem;
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }
        .saas-card:hover {
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.08);
        }
        .kpi-label {
            font-size: 0.78rem;
            font-weight: 600;
            color: #64748B;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin-bottom: 0.25rem;
        }
        .kpi-value {
            font-size: 1.65rem;
            font-weight: 800;
            color: #0F172A;
            line-height: 1.15;
        }
        .kpi-sub {
            font-size: 0.8rem;
            color: #475569;
            margin-top: 0.25rem;
        }

        /* Badges / Pills */
        .pill {
            display: inline-block;
            padding: 0.18rem 0.6rem;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            margin: 0.15rem 0.25rem 0.15rem 0;
        }
        .pill-blue { background: #EFF6FF; color: #1D4ED8; border: 1px solid #BFDBFE; }
        .pill-indigo { background: #EEF2FF; color: #4338CA; border: 1px solid #C7D2FE; }
        .pill-teal { background: #F0FDFA; color: #0F766E; border: 1px solid #99F6E4; }
        .pill-amber { background: #FFFBEB; color: #B45309; border: 1px solid #FDE68A; }
        .pill-rose { background: #FEF2F2; color: #B91C1C; border: 1px solid #FECACA; }
        .pill-slate { background: #F1F5F9; color: #334155; border: 1px solid #CBD5E1; }

        /* Empty State */
        .empty-state {
            background: #FFFFFF;
            border: 1.5px dashed #CBD5E1;
            border-radius: 16px;
            padding: 2.2rem 1.5rem;
            text-align: center;
            margin: 1rem 0;
        }
        .empty-state h3 {
            color: #0F172A;
            margin-bottom: 0.4rem;
            font-weight: 700;
        }
        .empty-state p {
            color: #64748B;
            max-width: 560px;
            margin: 0 auto;
            font-size: 0.94rem;
        }

        /* Loading Skeleton */
        @keyframes shimmer {
            0% { background-position: -400px 0; }
            100% { background-position: 400px 0; }
        }
        .skeleton-box {
            height: 74px;
            border-radius: 12px;
            background: linear-gradient(90deg, #E2E8F0 25%, #F1F5F9 50%, #E2E8F0 75%);
            background-size: 800px 100%;
            animation: shimmer 1.3s infinite linear;
            margin-bottom: 0.75rem;
        }

        /* Buttons */
        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #2563EB 0%, #4F46E5 100%);
            border: none;
            border-radius: 10px;
            font-weight: 600;
            transition: all 0.15s ease;
        }
        .stButton > button[kind="primary"]:hover {
            transform: translateY(-1px);
            box-shadow: 0 6px 16px rgba(37, 99, 235, 0.28);
        }
        .stDownloadButton > button {
            border-radius: 10px;
            font-weight: 600;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero(badge: str, title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="hero-banner">
            <div class="hero-badge">{html.escape(badge)}</div>
            <div class="hero-title">{html.escape(title)}</div>
            <p class="hero-sub">{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, subtext: str = "") -> None:
    st.markdown(
        f"""
        <div class="saas-card">
            <div class="kpi-label">{html.escape(label)}</div>
            <div class="kpi-value">{html.escape(value)}</div>
            <div class="kpi-sub">{html.escape(subtext)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, description: str) -> None:
    st.markdown(
        f"""
        <div class="empty-state">
            <h3>{html.escape(title)}</h3>
            <p>{html.escape(description)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_skeleton_cards(count: int = 3) -> None:
    boxes = "".join('<div class="skeleton-box"></div>' for _ in range(count))
    st.markdown(boxes, unsafe_allow_html=True)


def render_pills(items: List[str], variant: str = "blue", empty_label: str = "None") -> str:
    if not items:
        return f'<span class="pill pill-slate">{html.escape(empty_label)}</span>'
    return "".join(
        f'<span class="pill pill-{variant}">{html.escape(item)}</span>'
        for item in items
    )


def render_circular_score_gauge(score_10: float, label: str = "Overall Resume Score") -> None:
    """Render crisp SVG circular score gauge out of 10."""
    pct = max(0.0, min(100.0, score_10 * 10.0))
    radius = 56
    circumference = 2 * 3.14159265 * radius
    offset = circumference * (1 - pct / 100.0)

    if score_10 >= 7.5:
        stroke = "#0D9488"
        band = "Strong Profile"
    elif score_10 >= 5.5:
        stroke = "#2563EB"
        band = "Competitive Base"
    elif score_10 >= 4.0:
        stroke = "#D97706"
        band = "Developing"
    else:
        stroke = "#DC2626"
        band = "Needs Strengthening"

    st.markdown(
        f"""
        <div class="saas-card" style="text-align:center; padding: 1.35rem 1rem;">
            <div class="kpi-label">{html.escape(label)}</div>
            <svg width="148" height="148" viewBox="0 0 148 148" style="margin: 0.35rem auto; display:block;">
                <circle cx="74" cy="74" r="{radius}" fill="none" stroke="#E2E8F0" stroke-width="11" />
                <circle cx="74" cy="74" r="{radius}" fill="none" stroke="{stroke}" stroke-width="11"
                    stroke-linecap="round"
                    stroke-dasharray="{circumference:.2f}"
                    stroke-dashoffset="{offset:.2f}"
                    transform="rotate(-90 74 74)" />
                <text x="74" y="71" text-anchor="middle" font-size="28" font-weight="800" fill="#0F172A">{score_10:.1f}</text>
                <text x="74" y="92" text-anchor="middle" font-size="12" font-weight="600" fill="#64748B">out of 10</text>
            </svg>
            <span class="pill pill-indigo">{html.escape(band)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_category_score_chart(score_report: ScoreReport) -> go.Figure:
    names = [c.name for c in score_report.categories][::-1]
    scores = [c.score_out_of_10 for c in score_report.categories][::-1]
    weights = [f"{c.weight_percent}% weight ({c.weighted_points:.2f}/{c.max_points:.2f})" for c in score_report.categories][::-1]

    bar_colors = [
        "#0D9488" if s >= 7.5 else "#2563EB" if s >= 5.5 else "#D97706" if s >= 4.0 else "#DC2626"
        for s in scores
    ]

    fig = go.Figure(
        go.Bar(
            x=scores,
            y=names,
            orientation="h",
            marker_color=bar_colors,
            text=[f"{s:.1f}/10" for s in scores],
            textposition="outside",
            hovertext=weights,
            hoverinfo="text+x",
        )
    )
    fig.update_layout(
        height=310,
        margin=dict(l=10, r=45, t=18, b=20),
        xaxis=dict(range=[0, 11.2], title="Category Score (0-10)", gridcolor="#E2E8F0"),
        yaxis=dict(title=""),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#0F172A", size=12),
    )
    return fig


def render_skills_category_chart(skills: List[SkillEvidence]) -> go.Figure:
    counts: Dict[str, int] = {}
    for sk in skills:
        counts[sk.category] = counts.get(sk.category, 0) + 1

    cats = list(counts.keys())
    vals = list(counts.values())

    fig = go.Figure(
        go.Bar(
            x=vals,
            y=cats,
            orientation="h",
            marker_color="#4F46E5",
            text=vals,
            textposition="outside",
        )
    )
    fig.update_layout(
        height=320,
        margin=dict(l=10, r=35, t=15, b=20),
        xaxis=dict(title="Skills Identified", gridcolor="#E2E8F0", dtick=1),
        yaxis=dict(title="", autorange="reversed"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#0F172A", size=12),
    )
    return fig


def render_proficiency_donut(skills: List[SkillEvidence]) -> go.Figure:
    adv = sum(1 for s in skills if s.proficiency == "Advanced")
    inter = sum(1 for s in skills if s.proficiency == "Intermediate")
    beg = sum(1 for s in skills if s.proficiency == "Beginner")

    fig = go.Figure(
        go.Pie(
            labels=["Advanced", "Intermediate", "Beginner"],
            values=[adv, inter, beg],
            hole=0.58,
            marker_colors=["#0D9488", "#2563EB", "#94A3B8"],
            textinfo="label+value",
        )
    )
    fig.update_layout(
        height=300,
        margin=dict(l=10, r=10, t=20, b=10),
        showlegend=True,
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#0F172A", size=12),
    )
    return fig


def render_career_match_chart(matches: List[CareerMatch]) -> go.Figure:
    top = matches[:10][::-1]
    fig = go.Figure(
        go.Bar(
            x=[m.match_percentage for m in top],
            y=[m.role_name for m in top],
            orientation="h",
            marker_color=[
                "#0D9488" if m.match_percentage >= 78 else "#2563EB" if m.match_percentage >= 58 else "#D97706"
                for m in top
            ],
            text=[f"{m.match_percentage:.0f}% • {m.readiness_status}" for m in top],
            textposition="outside",
        )
    )
    fig.update_layout(
        height=380,
        margin=dict(l=10, r=90, t=15, b=20),
        xaxis=dict(range=[0, 125], title="Role Match %", gridcolor="#E2E8F0"),
        yaxis=dict(title=""),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#0F172A", size=12),
    )
    return fig


def render_interview_radar_chart(category_averages: Dict[str, float]) -> go.Figure:
    labels = list(category_averages.keys())
    values = list(category_averages.values())
    if labels:
        labels = labels + [labels[0]]
        values = values + [values[0]]

    fig = go.Figure(
        go.Scatterpolar(
            r=values,
            theta=labels,
            fill="toself",
            fillcolor="rgba(37, 99, 235, 0.20)",
            line=dict(color="#2563EB", width=2.5),
            marker=dict(size=7, color="#4F46E5"),
        )
    )
    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 10], gridcolor="#CBD5E1"),
            angularaxis=dict(gridcolor="#CBD5E1"),
            bgcolor="rgba(255,255,255,0.6)",
        ),
        showlegend=False,
        height=320,
        margin=dict(l=30, r=30, t=25, b=25),
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#0F172A", size=12),
    )
    return fig
