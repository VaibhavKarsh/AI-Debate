"""
Tournament-style debate UI with circular agent layout.
Features:
- Full automation after topic entry
- Circular agent positioning with curator in center
- Model selection dropdown
- Improved colors and visibility
- No response truncation
"""

import streamlit as st
import httpx
import asyncio
import time
from typing import Optional, List, Dict

# Backend API URL
API_BASE_URL = "http://localhost:8000"

# Agent display configuration (TRAIT-BASED)
AGENT_CONFIG = {
    "logical": {"emoji": "🧩", "color": "#2E86DE", "name": "Logical Thinker"},
    "emotional": {"emoji": "❤️", "color": "#EE5A6F", "name": "Passionate Advocate"},
    "skeptical": {"emoji": "🤔", "color": "#9C88FF", "name": "Critical Skeptic"},
    "idealistic": {"emoji": "⭐", "color": "#FFC312", "name": "Visionary Idealist"},
    "pragmatic": {"emoji": "🔧", "color": "#0ABDE3", "name": "Practical Realist"},
}

JUDGE_CONFIG = {
    "judge_1": {"name": "Judge Aria", "specialty": "Logic", "emoji": "⚖️"},
    "judge_2": {"name": "Judge Marcus", "specialty": "Persuasiveness", "emoji": "⚖️"},
    "judge_3": {"name": "Judge Sophia", "specialty": "Evidence", "emoji": "⚖️"},
}

# Page config
st.set_page_config(
    page_title="AI Tournament Debate",
    page_icon="🏆",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Custom CSS for better visibility and circular layout
st.markdown("""
<style>
    /* Hide sidebar */
    [data-testid="stSidebar"] {display: none;}
    
    /* Main background */
    .main {
        background-color: #F0F2F6;
    }
    
    /* Judge panel */
    .judge-panel {
        display: flex;
        justify-content: space-around;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 25px;
        border-radius: 15px;
        margin-bottom: 30px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
    }
    
    .judge-card {
        text-align: center;
        color: white;
        padding: 15px;
        flex: 1;
    }
    
    .judge-emoji {font-size: 2.5em; margin-bottom: 10px;}
    .judge-name {font-weight: bold; font-size: 1.2em; color: white;}
    .judge-specialty {font-size: 0.95em; opacity: 0.95; color: #E8E8E8;}
    
    /* Arena container */
    .arena-container {
        background: white;
        border-radius: 20px;
        padding: 40px;
        margin-bottom: 30px;
        box-shadow: 0 6px 16px rgba(0,0,0,0.1);
        position: relative;
        min-height: 500px;
    }
    
    /* Curator in center */
    .curator-center {
        position: absolute;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        text-align: center;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 30px;
        border-radius: 50%;
        width: 180px;
        height: 180px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: center;
        box-shadow: 0 8px 24px rgba(102, 126, 234, 0.4);
        z-index: 10;
    }
    
    .curator-emoji {font-size: 3.5em; margin-bottom: 5px;}
    .curator-label {font-weight: bold; font-size: 1.1em; color: white;}
    
    /* Agent cards in circle - absolute positioning */
    .agent-grid {
        position: relative;
        width: 100%;
        height: 600px;
        min-height: 600px;
    }
    
    .agent-card {
        position: absolute;
        background: white;
        padding: 20px;
        border-radius: 15px;
        text-align: center;
        width: 160px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.1);
        border: 3px solid #E0E0E0;
        transition: all 0.3s ease;
    }
    
    /* Position agents in circle around curator */
    .agent-card:nth-child(1) {
        top: 20px;
        left: 50%;
        transform: translateX(-50%);
    }
    
    .agent-card:nth-child(2) {
        top: 140px;
        right: 60px;
    }
    
    .agent-card:nth-child(3) {
        bottom: 140px;
        right: 60px;
    }
    
    .agent-card:nth-child(4) {
        bottom: 140px;
        left: 60px;
    }
    
    .agent-card:nth-child(5) {
        top: 140px;
        left: 60px;
    }
    
    .agent-card:hover {
        transform: translateY(-5px);
        box-shadow: 0 8px 20px rgba(0,0,0,0.15);
    }
    
    .agent-card.active {
        border-color: #FFD700;
        box-shadow: 0 0 20px rgba(255,215,0,0.5);
        animation: pulse 2s infinite;
    }
    
    .agent-card.eliminated {
        opacity: 0.4;
        filter: grayscale(80%);
        border-color: #BDBDBD;
    }
    
    @keyframes pulse {
        0%, 100% {box-shadow: 0 0 20px rgba(255,215,0,0.5);}
        50% {box-shadow: 0 0 30px rgba(255,215,0,0.8);}
    }
    
    .agent-emoji {font-size: 3em; margin-bottom: 10px;}
    .agent-name {font-weight: bold; font-size: 1.05em; color: #2C3E50; margin-bottom: 8px;}
    .agent-status {
        font-size: 0.85em; 
        padding: 4px 8px;
        border-radius: 12px;
        font-weight: 500;
    }
    .agent-status.active {background: #D5F4E6; color: #27AE60;}
    .agent-status.eliminated {background: #F8D7DA; color: #C0392B;}
    .agent-status.waiting {background: #E8E8E8; color: #7F8C8D;}
    
    /* Tournament status */
    .status-banner {
        background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
        color: white;
        padding: 20px;
        border-radius: 12px;
        margin: 20px 0;
        text-align: center;
        font-size: 1.1em;
        font-weight: 500;
        box-shadow: 0 4px 12px rgba(0,0,0,0.1);
    }
    
    /* Debate log */
    .debate-log {
        background: white;
        border-radius: 15px;
        padding: 25px;
        max-height: 600px;
        overflow-y: auto;
        box-shadow: 0 4px 12px rgba(0,0,0,0.1);
    }
    
    .log-entry {
        padding: 18px;
        margin-bottom: 18px;
        border-left: 5px solid #3498DB;
        background: #F8F9FA;
        border-radius: 8px;
    }
    
    .log-entry.announcement {
        border-left-color: #FFD700;
        background: linear-gradient(135deg, #FFF9E6 0%, #FFECB3 100%);
    }
    
    .log-agent {
        font-weight: bold; 
        color: #2C3E50;
        font-size: 1.05em;
        margin-bottom: 8px;
    }
    .log-content {
        margin-top: 10px; 
        line-height: 1.7;
        color: #34495E;
        font-size: 0.95em;
    }
    .log-time {
        font-size: 0.8em; 
        color: #95A5A6; 
        margin-top: 8px;
        font-style: italic;
    }
    
    /* Winner display */
    .winner-card {
        background: linear-gradient(135deg, #FFD700 0%, #FFA500 100%);
        padding: 50px;
        border-radius: 20px;
        text-align: center;
        margin: 30px 0;
        box-shadow: 0 10px 30px rgba(255,215,0,0.4);
        animation: celebrate 3s ease-in-out infinite;
    }
    
    @keyframes celebrate {
        0%, 100% {transform: scale(1);}
        50% {transform: scale(1.05);}
    }
    
    .winner-emoji {font-size: 6em; margin-bottom: 10px;}
    .winner-title {
        font-size: 2.5em; 
        font-weight: bold; 
        color: #2C3E50; 
        margin: 20px 0;
        text-shadow: 2px 2px 4px rgba(0,0,0,0.1);
    }
    .winner-scores {
        font-size: 1.3em; 
        color: #34495E;
        font-weight: 500;
    }
    
    /* Deciding Results Status */
    .deciding-status {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 15px 20px;
        border-radius: 10px;
        margin: 10px 0;
        font-weight: bold;
        animation: pulse 1.5s ease-in-out infinite;
        text-align: center;
    }
    
    @keyframes pulse {
        0%, 100% { opacity: 1; transform: scale(1); }
        50% { opacity: 0.7; transform: scale(1.02); }
    }
    
    .judge-deciding {
        display: inline-block;
        margin-left: 10px;
        animation: bounce 1s ease-in-out infinite;
    }
    
    @keyframes bounce {
        0%, 100% { transform: translateY(0); }
        50% { transform: translateY(-5px); }
    }
    
    /* Score Chart Container */
    .score-chart-container {
        background: #F8F9FA;
        padding: 20px;
        border-radius: 12px;
        margin: 20px 0;
        box-shadow: 0 2px 10px rgba(0,0,0,0.05);
    }
    
    .score-title {
        font-size: 1.3em;
        font-weight: bold;
        color: #2C3E50;
        margin-bottom: 15px;
    }
    
    /* Score Bar */
    .score-bar {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        padding: 12px;
        border-radius: 8px;
        margin: 10px 0;
        color: white;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    
    .score-agent-name {
        font-weight: bold;
        flex: 1;
    }
    
    .score-value {
        font-size: 1.2em;
        font-weight: bold;
        margin-left: 10px;
    }
    
    /* Scrollbar styling */
    .debate-log::-webkit-scrollbar {
        width: 8px;
    }
    .debate-log::-webkit-scrollbar-track {
        background: #F0F0F0;
        border-radius: 10px;
    }
    .debate-log::-webkit-scrollbar-thumb {
        background: #BDC3C7;
        border-radius: 10px;
    }
    .debate-log::-webkit-scrollbar-thumb:hover {
        background: #95A5A6;
    }
</style>
""", unsafe_allow_html=True)


# Initialize session state
if "debate_id" not in st.session_state:
    st.session_state.debate_id = None
if "tournament_running" not in st.session_state:
    st.session_state.tournament_running = False
if "tournament_complete" not in st.session_state:
    st.session_state.tournament_complete = False
if "winner_scrolled" not in st.session_state:
    st.session_state.winner_scrolled = False


def render_score_chart(status: Dict):
    """Render a score chart showing total scores for all agents"""
    final_scores = status.get("final_scores", {})
    
    if not final_scores:
        return
    
    # Map agent IDs to names
    agent_names = {}
    for agent_id, config in AGENT_CONFIG.items():
        agent_names[agent_id] = config.get("name", agent_id)
    
    # Sort by score descending
    sorted_scores = sorted(final_scores.items(), key=lambda x: x[1], reverse=True)
    
    st.markdown("### 📊 Final Scores")
    st.markdown('<div class="score-chart-container">', unsafe_allow_html=True)
    
    max_score = max(final_scores.values()) if final_scores else 100
    
    for i, (agent_id, score) in enumerate(sorted_scores):
        agent_name = agent_names.get(agent_id, agent_id)
        agent_emoji = AGENT_CONFIG.get(agent_id, {}).get("emoji", "🤖")
        
        # Calculate percentage width
        percentage = (score / max_score) * 100 if max_score > 0 else 0
        
        # Color based on rank
        if i == 0:
            color = "linear-gradient(90deg, #FFD700 0%, #FFA500 100%)"  # Gold
            medal = "🥇"
        elif i == 1:
            color = "linear-gradient(90deg, #C0C0C0 0%, #A9A9A9 100%)"  # Silver
            medal = "🥈"
        elif i == 2:
            color = "linear-gradient(90deg, #CD7F32 0%, #B87333 100%)"  # Bronze
            medal = "🥉"
        else:
            color = "linear-gradient(90deg, #667eea 0%, #764ba2 100%)"
            medal = "   "
        
        st.markdown(f"""
            <div style="margin: 10px 0;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 5px;">
                    <span style="font-weight: bold; font-size: 1.1em;">{medal} {agent_emoji} {agent_name}</span>
                    <span style="font-size: 1.2em; font-weight: bold; color: #667eea;">{score:.1f}</span>
                </div>
                <div style="background: #E0E0E0; border-radius: 10px; height: 25px; overflow: hidden;">
                    <div style="background: {color}; height: 100%; width: {percentage}%; display: flex; align-items: center; justify-content: flex-end; padding-right: 10px; color: white; font-weight: bold; font-size: 0.85em;">
                        {percentage:.0f}%
                    </div>
                </div>
            </div>
        """, unsafe_allow_html=True)
    
    st.markdown('</div>', unsafe_allow_html=True)


def show_winner_celebration(winner_id: str, winner_config: Dict):
    """Show winner celebration with effects"""
    st.balloons()
    
    st.markdown(f"""
    <div class="winner-card" id="winner-section">
        <div class="winner-emoji">{winner_config['emoji']}</div>
        <div class="winner-title">🏆 CHAMPION 🏆</div>
        <div class="winner-title" style="font-size: 2em; color: #FFD700;">{winner_config['name']}</div>
        <div style="font-size: 1.2em; margin-top: 20px; color: #2C3E50;">
            ✨ Tournament Victor ✨
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # Auto-scroll JavaScript
    st.markdown("""
    <script>
        setTimeout(function() {
            var element = document.getElementById('winner-section');
            if (element) {
                element.scrollIntoView({behavior: 'smooth', block: 'center'});
            }
        }, 500);
    </script>
    """, unsafe_allow_html=True)


async def start_tournament(topic: str, difficulty: str, agent_model: str):
    """Start a new tournament"""
    async with httpx.AsyncClient(timeout=180.0) as client:
        response = await client.post(
            f"{API_BASE_URL}/api/tournament/start",
            json={
                "topic": topic,
                "difficulty": difficulty,
                "agent_model": agent_model
            }
        )
        return response.json()


async def get_tournament_status(debate_id: str):
    """Get current tournament status"""
    async with httpx.AsyncClient(timeout=180.0) as client:
        response = await client.get(
            f"{API_BASE_URL}/api/tournament/{debate_id}/status"
        )
        return response.json()


async def get_available_models():
    """Get list of available Ollama models from backend"""
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(
                f"{API_BASE_URL}/api/tournament/models/available"
            )
            data = response.json()
            return data.get("models", [])
        except:
            return []


async def get_round_scores(debate_id: str, round_number: int):
    """Fetch judge scores for a specific round"""
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(
                f"{API_BASE_URL}/api/tournament/{debate_id}/scores/{round_number}"
            )
            return response.json()
        except Exception as e:
            st.warning(f"Could not fetch scores: {e}")
            return None


def display_judge_scores(scores_data: dict):
    """Display judges' deliberation and scores"""
    if not scores_data or not scores_data.get("scores"):
        return
    
    st.markdown("### ⚖️ Judges' Deliberation & Scores")
    
    # Judge info
    judge_info = {
        "judge_1": {"name": "🎯 Judge Aria", "specialty": "Logic", "emoji": "⚖️"},
        "judge_2": {"name": "💬 Judge Marcus", "specialty": "Persuasiveness", "emoji": "⚖️"},
        "judge_3": {"name": "📋 Judge Sophia", "specialty": "Evidence", "emoji": "⚖️"},
    }
    
    by_agent = scores_data.get("by_agent", {})
    by_judge = scores_data.get("by_judge", {})
    
    # Create tabs for different views
    tab1, tab2, tab3 = st.tabs(["📊 By Agent", "⚖️ By Judge", "🏆 Final Totals"])
    
    # TAB 1: Scores by Agent
    with tab1:
        for agent_id, agent_scores in by_agent.items():
            # Agent name
            agent_config = AGENT_CONFIG.get(agent_id, {"emoji": "🤖", "name": agent_id})
            
            with st.expander(f"{agent_config['emoji']} {agent_config['name']}", expanded=True):
                # Create scoreboard
                cols = st.columns(3)
                
                for score_data in agent_scores:
                    judge_id = score_data["judge_id"]
                    judge_name = judge_info.get(judge_id, {}).get("name", judge_id)
                    
                    with cols[0] if judge_id == "judge_1" else (cols[1] if judge_id == "judge_2" else cols[2]):
                        st.markdown(f"**{judge_name}**")
                        
                        total = score_data["total_score"]
                        
                        # Color code based on score
                        if total >= 22:
                            color = "🟢"  # Excellent
                        elif total >= 18:
                            color = "🟡"  # Good
                        elif total >= 14:
                            color = "🟠"  # Fair
                        else:
                            color = "🔴"  # Poor
                        
                        st.metric("Score", f"{total:.1f}/25", f"{color}", label_visibility="collapsed")
                        
                        # Breakdown
                        st.caption(f"Logic: {score_data.get('logic_score', 0):.1f}")
                        st.caption(f"Persuasiveness: {score_data.get('persuasiveness_score', 0):.1f}")
                        st.caption(f"Evidence: {score_data.get('evidence_score', 0):.1f}")
                        st.caption(f"Refutation: {score_data.get('refutation_score', 0):.1f}")
    
    # TAB 2: Scores by Judge
    with tab2:
        for judge_id, judge_scores in by_judge.items():
            judge_details = judge_info.get(judge_id, {"name": judge_id, "specialty": ""})
            
            with st.expander(f"{judge_details['name']} - {judge_details['specialty']}", expanded=True):
                # Rank agents by this judge's scores
                ranked = sorted(judge_scores, key=lambda x: x["total_score"], reverse=True)
                
                for rank, score_data in enumerate(ranked, 1):
                    agent_id = score_data["agent_id"]
                    agent_config = AGENT_CONFIG.get(agent_id, {"emoji": "🤖", "name": agent_id})
                    total = score_data["total_score"]
                    
                    # Medal
                    if rank == 1:
                        medal = "🥇"
                    elif rank == 2:
                        medal = "🥈"
                    elif rank == 3:
                        medal = "🥉"
                    else:
                        medal = f"#{rank}"
                    
                    # Progress bar
                    col1, col2 = st.columns([1, 4])
                    with col1:
                        st.write(f"{medal}")
                    with col2:
                        percentage = (total / 25) * 100
                        st.progress(percentage / 100, text=f"{agent_config['name']}: {total:.1f}/25")
    
    # TAB 3: Final Totals
    with tab3:
        final_totals = scores_data.get("final_totals", {})
        
        if final_totals:
            # Sort by score
            sorted_agents = sorted(final_totals.items(), key=lambda x: x[1], reverse=True)
            
            st.markdown("**Final Scores Across All Judges:**")
            
            for rank, (agent_id, total_score) in enumerate(sorted_agents, 1):
                agent_config = AGENT_CONFIG.get(agent_id, {"emoji": "🤖", "name": agent_id})
                
                # Medal
                if rank == 1:
                    medal = "🥇"
                    color = "gold"
                elif rank == 2:
                    medal = "🥈"
                    color = "silver"
                elif rank == 3:
                    medal = "🥉"
                    color = "orange"
                else:
                    medal = f"#{rank}"
                    color = "gray"
                
                avg_score = total_score / 3  # 3 judges
                max_possible = 75  # 3 judges * 25 max
                percentage = (total_score / max_possible) * 100
                
                st.markdown(f"""
                <div style="background: linear-gradient(90deg, #667eea 0%, #764ba2 100%); padding: 12px; border-radius: 8px; margin: 10px 0; color: white; display: flex; justify-content: space-between; align-items: center;">
                    <span style="font-weight: bold; font-size: 1.1em;">{medal} {agent_config['emoji']} {agent_config['name']}</span>
                    <span style="font-size: 1.3em; font-weight: bold;">{total_score:.1f} / 75 pts</span>
                </div>
                """, unsafe_allow_html=True)
                
                # Show percentage bar
                st.progress(percentage / 100)


async def run_complete_tournament(debate_id: str, status_placeholder, display_container):
    """Run the entire tournament with simple real-time streaming display"""
    async with httpx.AsyncClient(timeout=600.0) as client:
        try:
            # Step 1: Opening announcement
            status_placeholder.markdown('<div class="status-banner">🎭 Curator making opening announcement...</div>', unsafe_allow_html=True)
            await client.post(
                f"{API_BASE_URL}/api/tournament/{debate_id}/announcement/opening",
                json={"round_number": 1}
            )
            await asyncio.sleep(1)
            
            # Display opening announcement
            status = await get_tournament_status(debate_id)
            if status.get("announcements"):
                latest_announcement = status["announcements"][-1]
                st.markdown("### 🎭 Curator's Opening")
                st.info(latest_announcement["content"])
            
            await asyncio.sleep(2)
            
            # Step 2: Round 1 start announcement
            status_placeholder.markdown('<div class="status-banner">🎬 Starting Round 1...</div>', unsafe_allow_html=True)
            await client.post(
                f"{API_BASE_URL}/api/tournament/{debate_id}/announcement/round_start",
                json={"round_number": 1}
            )
            await asyncio.sleep(1)
            
            # Display round 1 start
            status = await get_tournament_status(debate_id)
            if len(status.get("announcements", [])) >= 2:
                latest_announcement = status["announcements"][-1]
                st.markdown("### 📢 Round 1 Begins")
                st.info(latest_announcement["content"])
            
            await asyncio.sleep(1)
            
            # Step 3: Execute Round 1 with SIMPLE real-time polling
            status_placeholder.markdown('<div class="status-banner">⚡ Round 1 in progress...</div>', unsafe_allow_html=True)
            
            # Start execution in background
            execute_task = asyncio.create_task(
                client.post(f"{API_BASE_URL}/api/tournament/{debate_id}/execute-round/1")
            )
            
            # Create a container for displaying responses
            responses_container = st.container()
            
            # Simple polling: check for new responses every second
            previous_turn_count = 0
            displayed_turn_ids = set()
            
            while not execute_task.done():
                status = await get_tournament_status(debate_id)
                current_turns = status.get("recent_turns", [])
                
                # Display any new responses
                if len(current_turns) > previous_turn_count:
                    with responses_container:
                        for turn in current_turns[previous_turn_count:]:
                            turn_id = turn.get("id", "")
                            if turn_id not in displayed_turn_ids:
                                agent_name = turn.get("agent_name", "Unknown")
                                agent_emoji = AGENT_CONFIG.get(turn.get("agent_id", ""), {}).get("emoji", "🤖")
                                
                                # Show response
                                st.markdown(f"### {agent_emoji} {agent_name}")
                                st.write(turn.get("content", ""))
                                st.markdown("---")
                                
                                displayed_turn_ids.add(turn_id)
                    
                    previous_turn_count = len(current_turns)
                
                await asyncio.sleep(1)  # Check every second
            
            # Make sure we got all responses
            await execute_task
            status = await get_tournament_status(debate_id)
            final_turns = status.get("recent_turns", [])
            
            if len(final_turns) > previous_turn_count:
                with responses_container:
                    for turn in final_turns[previous_turn_count:]:
                        turn_id = turn.get("id", "")
                        if turn_id not in displayed_turn_ids:
                            agent_name = turn.get("agent_name", "Unknown")
                            agent_emoji = AGENT_CONFIG.get(turn.get("agent_id", ""), {}).get("emoji", "🤖")
                            st.markdown(f"### {agent_emoji} {agent_name}")
                            st.write(turn.get("content", ""))
                            st.markdown("---")
                            
                            displayed_turn_ids.add(turn_id)
            
            st.success("✅ Round 1 complete - All agents have presented!")
            await asyncio.sleep(2)
            
            # Step 4: Score Round 1
            status_placeholder.markdown('<div class="deciding-status">🤔 Judges are deciding results... <span class="judge-deciding">⚖️</span></div>', unsafe_allow_html=True)
            await client.post(
                f"{API_BASE_URL}/api/tournament/{debate_id}/score-round/1"
            )
            await asyncio.sleep(2)
            
            # Display Round 1 scores
            scores_data = await get_round_scores(debate_id, 1)
            if scores_data:
                display_judge_scores(scores_data)
                await asyncio.sleep(3)  # Give time to read scores
            
            # Step 5: Determine elimination
            status_placeholder.markdown('<div class="status-banner">🔍 Determining elimination...</div>', unsafe_allow_html=True)
            response = await client.post(
                f"{API_BASE_URL}/api/tournament/{debate_id}/eliminate"
            )
            elimination = response.json()
            
            # Step 6: Advancement announcement
            await client.post(
                f"{API_BASE_URL}/api/tournament/{debate_id}/announcement/advancing",
                json={
                    "round_number": 1,
                    "advancing_agents": elimination['advancing_agents']
                }
            )
            await asyncio.sleep(2)
            
            # Step 7: Generate Round 2 topic
            status_placeholder.markdown('<div class="status-banner">💡 Judges generating Round 2 topic...</div>', unsafe_allow_html=True)
            response = await client.post(
                f"{API_BASE_URL}/api/tournament/{debate_id}/generate-round2-topic"
            )
            await asyncio.sleep(2)
            
            # Step 8: Round 2 start announcement
            status_placeholder.markdown('<div class="status-banner">🎬 Starting Round 2 (Finals)...</div>', unsafe_allow_html=True)
            await client.post(
                f"{API_BASE_URL}/api/tournament/{debate_id}/announcement/round_start",
                json={"round_number": 2}
            )
            await asyncio.sleep(1)
            
            # Display round 2 start
            status = await get_tournament_status(debate_id)
            announcements = status.get("announcements", [])
            if announcements:
                st.markdown("### 📢 Round 2 - The Finals")
                st.info(announcements[-1]["content"])
            
            await asyncio.sleep(1)
            
            # Step 9: Execute Round 2 with SIMPLE real-time polling
            status_placeholder.markdown('<div class="status-banner">⚡ Round 2 in progress...</div>', unsafe_allow_html=True)
            
            # Start execution in background
            previous_turn_count = len(status.get("recent_turns", []))  # Count from Round 1
            execute_task = asyncio.create_task(
                client.post(f"{API_BASE_URL}/api/tournament/{debate_id}/execute-round/2")
            )
            
            # Create container for Round 2 responses
            round2_container = st.container()
            displayed_turn_ids_r2 = set()
            
            # Simple polling
            while not execute_task.done():
                status = await get_tournament_status(debate_id)
                current_turns = status.get("recent_turns", [])
                
                # Display any new responses
                if len(current_turns) > previous_turn_count:
                    with round2_container:
                        for turn in current_turns[previous_turn_count:]:
                            turn_id = turn.get("id", "")
                            if turn_id not in displayed_turn_ids_r2:
                                agent_name = turn.get("agent_name", "Unknown")
                                agent_emoji = AGENT_CONFIG.get(turn.get("agent_id", ""), {}).get("emoji", "🤖")
                                
                                st.markdown(f"### {agent_emoji} {agent_name}")
                                st.write(turn.get("content", ""))
                                st.markdown("---")
                                
                                displayed_turn_ids_r2.add(turn_id)
                    
                    previous_turn_count = len(current_turns)
                
                await asyncio.sleep(1)
            
            # Get final responses
            await execute_task
            status = await get_tournament_status(debate_id)
            final_turns = status.get("recent_turns", [])
            
            if len(final_turns) > previous_turn_count:
                with round2_container:
                    for turn in final_turns[previous_turn_count:]:
                        turn_id = turn.get("id", "")
                        if turn_id not in displayed_turn_ids_r2:
                            agent_name = turn.get("agent_name", "Unknown")
                            agent_emoji = AGENT_CONFIG.get(turn.get("agent_id", ""), {}).get("emoji", "🤖")
                            st.markdown(f"### {agent_emoji} {agent_name}")
                            st.write(turn.get("content", ""))
                            st.markdown("---")
                            
                            displayed_turn_ids_r2.add(turn_id)
            
            st.success("✅ Round 2 complete - Finals finished!")
            await asyncio.sleep(2)

            
            # Step 10: Score Round 2
            status_placeholder.markdown('<div class="deciding-status">🤔 Judges are deciding results... <span class="judge-deciding">⚖️</span></div>', unsafe_allow_html=True)
            await client.post(
                f"{API_BASE_URL}/api/tournament/{debate_id}/score-round/2"
            )
            await asyncio.sleep(2)
            
            # Display Round 2 scores
            scores_data = await get_round_scores(debate_id, 2)
            if scores_data:
                display_judge_scores(scores_data)
                await asyncio.sleep(3)  # Give time to read scores
            
            # Step 11: Determine winner
            status_placeholder.markdown('<div class="status-banner">🏆 Determining winner...</div>', unsafe_allow_html=True)
            response = await client.post(
                f"{API_BASE_URL}/api/tournament/{debate_id}/determine-winner"
            )
            response.raise_for_status()  # Raise exception for HTTP errors
            winner_data = response.json()
            
            # Check if response contains error
            if "detail" in winner_data and isinstance(winner_data.get("detail"), str):
                raise Exception(f"Failed to determine winner: {winner_data['detail']}")
            
            if "winner_id" not in winner_data:
                raise Exception("Invalid winner response: missing winner_id")
            
            # Step 12: Winner announcement
            await client.post(
                f"{API_BASE_URL}/api/tournament/{debate_id}/announcement/winner",
                json={
                    "round_number": 2,
                    "winner_id": winner_data['winner_id'],
                    "is_tie": winner_data.get('is_tie', False)
                }
            )
            
            # Step 13: Complete tournament
            await client.post(
                f"{API_BASE_URL}/api/tournament/{debate_id}/complete"
            )
            
            status_placeholder.markdown('<div class="status-banner">✅ Tournament Complete!</div>', unsafe_allow_html=True)
            st.session_state.tournament_complete = True
            st.balloons()
            
        except Exception as e:
            error_msg = str(e)
            status_placeholder.markdown(f'<div class="status-banner">❌ Error: {error_msg}</div>', unsafe_allow_html=True)
            st.error(f"Tournament failed: {error_msg}\n\nThis often happens if Ollama models aren't available. Check that your Ollama server is running and has models installed.")


def render_judge_panel():
    """Render the judge panel at the top"""
    st.markdown('<div class="judge-panel">', unsafe_allow_html=True)
    
    cols = st.columns(3)
    for i, (judge_id, config) in enumerate(JUDGE_CONFIG.items()):
        with cols[i]:
            st.markdown(f"""
                <div class="judge-card">
                    <div class="judge-emoji">{config['emoji']}</div>
                    <div class="judge-name">{config['name']}</div>
                    <div class="judge-specialty">{config['specialty']}</div>
                </div>
            """, unsafe_allow_html=True)
    
    st.markdown('</div>', unsafe_allow_html=True)


def render_agent_arena(status: Dict):
    """Render the agent arena with curator in center"""
    st.markdown('<div class="arena-container">', unsafe_allow_html=True)
    
    # Curator in center
    st.markdown("""
        <div class="curator-center">
            <div class="curator-emoji">🎭</div>
            <div class="curator-label">The Curator</div>
        </div>
    """, unsafe_allow_html=True)
    
    st.markdown('</div>', unsafe_allow_html=True)
    
    # Agent cards in circular arrangement (using grid for now)
    active_agents = status.get("active_agents", [])
    eliminated_agents = status.get("eliminated_agents", [])
    
    st.markdown('<div class="agent-grid">', unsafe_allow_html=True)
    
    all_agents = ["logical", "emotional", "skeptical", "idealistic", "pragmatic"]
    for agent_id in all_agents:
        config = AGENT_CONFIG.get(agent_id, {"emoji": "🤖", "color": "#95A5A6", "name": agent_id})
        is_active = agent_id in active_agents
        is_eliminated = agent_id in eliminated_agents
        
        status_class = "active" if is_active else ("eliminated" if is_eliminated else "waiting")
        status_text = "🟢 Active" if is_active else ("❌ Eliminated" if is_eliminated else "⏳ Waiting")
        card_class = "active" if is_active and not st.session_state.tournament_complete else ("eliminated" if is_eliminated else "")
        
        st.markdown(f"""
            <div class="agent-card {card_class}">
                <div class="agent-emoji">{config['emoji']}</div>
                <div class="agent-name">{config['name']}</div>
                <div class="agent-status {status_class}">{status_text}</div>
            </div>
        """, unsafe_allow_html=True)
    
    st.markdown('</div>', unsafe_allow_html=True)


def render_debate_log(status: Dict):
    """Render the debate log/transcript - NO TRUNCATION"""
    st.markdown("### 📜 Debate Transcript")
    
    with st.container():
        st.markdown('<div class="debate-log">', unsafe_allow_html=True)
        
        # Show announcements
        announcements = status.get("announcements", [])
        turns = status.get("recent_turns", [])
        
        # Combine and sort by time
        all_entries = []
        for ann in announcements:
            all_entries.append({
                "type": "announcement",
                "content": ann["content"],
                "time": ann.get("created_at", ""),
                "title": f"🎭 Curator - {ann['type'].replace('_', ' ').title()}"
            })
        
        for turn in turns:
            agent_config = AGENT_CONFIG.get(turn['agent_id'], {})
            all_entries.append({
                "type": "turn",
                "content": turn["response"],
                "time": turn.get("created_at", ""),
                "title": f"{agent_config.get('emoji', '🤖')} {agent_config.get('name', turn['agent_name'])}"
            })
        
        # Sort by time (most recent last)
        all_entries.sort(key=lambda x: x["time"])
        
        # Display entries - FULL CONTENT, NO TRUNCATION
        for entry in all_entries:
            entry_class = "announcement" if entry["type"] == "announcement" else ""
            st.markdown(f"""
                <div class="log-entry {entry_class}">
                    <div class="log-agent">{entry['title']}</div>
                    <div class="log-content">{entry['content']}</div>
                    <div class="log-time">{entry['time'][:19] if entry['time'] else ''}</div>
                </div>
            """, unsafe_allow_html=True)
        
        st.markdown('</div>', unsafe_allow_html=True)


def main():
    """Main app"""
    st.markdown("<h1 style='text-align: center;'>🏆 AI Tournament Debate Arena</h1>", unsafe_allow_html=True)
    
    # Configuration phase
    if not st.session_state.debate_id:
        st.markdown("### 🎬 Configure Tournament")
        
        # Fetch available models
        available_models = asyncio.run(get_available_models())
        if not available_models:
            st.error("⚠️ Could not fetch available Ollama models. Is Ollama running?")
            st.info("Start Ollama with: ollama serve")
            return
        
        col1, col2 = st.columns(2)
        
        with col1:
            topic = st.text_input(
                "Debate Topic",
                value="Should artificial intelligence development be regulated by governments?",
                help="Enter the topic for Round 1. Judges will generate Round 2 topic."
            )
            
            st.markdown("**Difficulty Settings:**")
            difficulty = st.radio(
                "Select Difficulty",
                options=["easy", "normal", "hard"],
                index=0,
                help="",
                horizontal=True
            )
            
            # Show difficulty explanation
            if difficulty == "easy":
                st.info("🟢 **Easy:** Fast responses, lower temperature (0.7) - good for testing")
            elif difficulty == "normal":
                st.info("🟡 **Normal:** Balanced responses, medium temperature (0.8) - recommended")
            else:
                st.info("🔴 **Hard:** Creative responses, higher temperature (0.9) - most dramatic")
            
            st.markdown("""
            **Note:** Difficulty affects response *creativity*, not judge criticism.
            - Judges always use the same scoring criteria
            - Difficulty only changes temperature and response delays
            - Higher difficulty = more creative/varied responses
            """)
        
        with col2:
            st.markdown("**Agent Model:**")
            agent_model = st.selectbox(
                "Select Model for 5 Debating Agents",
                options=available_models,
                index=0,
                help="Choose which Ollama model the agents will use"
            )
            
            # Get model info
            if agent_model:
                # Extract size from model name
                model_size_map = {
                    "1.7b": "Fast ⚡",
                    "3b": "Balanced ⚖️",
                    "4b": "Quality ✨",
                    "8b": "Advanced 🚀",
                    "embedding": "❌ (Use for embedding only)"
                }
                
                model_size = next((size for size in model_size_map if size in agent_model), "")
                speed_info = model_size_map.get(model_size, "")
                
                if speed_info:
                    st.success(f"Selected: {agent_model} {speed_info}")
            
            st.divider()
            st.markdown("**Fixed Models:**")
            st.info("📌 Judges: qwen3:8b (consistent scoring)\n📌 Curator: qwen3:4b (dramatic)")
        
        if st.button("🚀 Start Tournament (Fully Automated)", type="primary", use_container_width=True):
            if not topic or len(topic) < 5:
                st.error("Please enter a topic (at least 5 characters)")
            else:
                with st.spinner("Initializing tournament..."):
                    result = asyncio.run(start_tournament(topic, difficulty, agent_model))
                    st.session_state.debate_id = result["debate_id"]
                    st.session_state.tournament_running = True
                    st.rerun()
    
    # Tournament in progress or complete
    elif st.session_state.debate_id:
        # Fetch current status from backend
        try:
            status = asyncio.run(get_tournament_status(st.session_state.debate_id))
        except:
            status = {}
        
        # Start automated tournament if just initialized
        if st.session_state.tournament_running and not st.session_state.tournament_complete:
            # Mark as started immediately (don't wait for completion)
            st.session_state.tournament_running = False
            
            # Call the backend endpoint that runs tournament in background
            try:
                async def trigger_tournament():
                    async with httpx.AsyncClient(timeout=10.0) as client:
                        # This endpoint returns immediately (202 Accepted)
                        response = await client.post(
                            f"{API_BASE_URL}/api/tournament/{st.session_state.debate_id}/run-complete"
                        )
                        return response.status_code == 202
                
                asyncio.run(trigger_tournament())
            except:
                pass  # Silent fail - tournament may already be running
        
        # Check if tournament is complete
        is_complete = status.get("winner_agent_id") is not None
        
        # Display tournament progress
        st.markdown("### 🎭 Tournament Progress")
        
        # Show winner if determined with celebration
        if status.get("winner_agent_id"):
            winner_id = status["winner_agent_id"]
            winner_config = AGENT_CONFIG.get(winner_id, {"emoji": "🤖", "name": winner_id})
            
            # Show score chart before winner announcement
            render_score_chart(status)
            
            st.markdown("---")
            
            # Show winner celebration with effects
            show_winner_celebration(winner_id, winner_config)
            
            st.markdown("---")
        
        # Interleave announcements and agent responses chronologically
        announcements = status.get("announcements", [])
        recent_turns = status.get("recent_turns", [])
        
        # Create combined timeline with timestamps
        timeline = []
        
        # Add announcements to timeline
        for announcement in announcements:
            timeline.append({
                "type": "announcement",
                "data": announcement,
                "timestamp": announcement.get("created_at", ""),
            })
        
        # Add turns to timeline
        for turn in recent_turns:
            timeline.append({
                "type": "turn",
                "data": turn,
                "timestamp": turn.get("created_at", ""),
            })
        
        # Sort by timestamp
        timeline.sort(key=lambda x: x.get("timestamp", ""))
        
        # Display interleaved content
        if timeline:
            for item in timeline:
                if item["type"] == "announcement":
                    announcement = item["data"]
                    announcement_type = announcement.get("type", "")
                    content = announcement.get("content", "")
                    
                    # Skip empty announcements
                    if not content:
                        continue
                    
                    # Different styling based on announcement type
                    if announcement_type == "agent_introduction":
                        # Agent intro - subtle box
                        st.markdown(f"**🎤 Curator:** {content}")
                    elif announcement_type == "opening":
                        st.info(f"**� Opening**\n\n{content}")
                    elif announcement_type == "round_start":
                        st.warning(f"**🔔 Round Start**\n\n{content}")
                    elif announcement_type == "advancing":
                        st.success(f"**✅ Advancing**\n\n{content}")
                    elif announcement_type == "winner":
                        st.balloons()
                        st.success(f"**🏆 Winner**\n\n{content}")
                    else:
                        st.info(content)
                
                elif item["type"] == "turn":
                    turn = item["data"]
                    agent_name = turn.get("agent_name", "Unknown")
                    agent_id = turn.get("agent_id", "")
                    agent_emoji = AGENT_CONFIG.get(agent_id, {}).get("emoji", "🤖")
                    response_content = turn.get("response", "")
                    round_number = turn.get("round_number", 1)
                    
                    if response_content:  # Only show if we have content
                        # Create expander for better organization
                        with st.expander(f"{agent_emoji} {agent_name} - Round {round_number}", expanded=True):
                            st.write(response_content)
        else:
            st.info("⏳ Waiting for tournament to begin...")
        
        # Reset button if tournament is complete
        if is_complete:
            st.markdown("---")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("🔄 Start New Tournament", use_container_width=True):
                    st.session_state.debate_id = None
                    st.session_state.tournament_running = False
                    st.session_state.tournament_complete = False
                    st.rerun()
            with col2:
                if st.button("📊 View Stats", use_container_width=True):
                    st.info("Stats feature coming soon!")
        else:
            # Auto-refresh every 2 seconds if tournament is not complete
            time.sleep(2)
            st.rerun()


if __name__ == "__main__":
    main()
