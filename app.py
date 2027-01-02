import eventlet
eventlet.monkey_patch()
from agents.data_analyst_agent import DataAnalystAgent
from agents.proactive_agent import proactive_agent

import io
import os
import tempfile
import uuid
import pandas as pd
from flask import Flask, request, jsonify, render_template
from flask_socketio import SocketIO, emit
from threading import Thread
import time

from agents.manager_agent import ManagerAgent
from config import settings
from memory.enhanced_memory import get_plan_for_run, write_short, memory_store
from memory import memory_store as mem_store

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ['FLASK_SECRET_KEY']

socketio = SocketIO(app, cors_allowed_origins='*')

SERPER_API_KEY = settings.config.SERPER_API_KEY
GOOGLE_API_KEY = settings.config.GOOGLE_API_KEY
os.environ['SERPER_API_KEY'] = SERPER_API_KEY

MASTODON_INSTANCE = os.getenv('MASTODON_INSTANCE', 'https://mastodon.social')
MASTODON_TOKEN = os.getenv('MASTODON_TOKEN', '')

data_analyst = DataAnalystAgent(socketio=socketio)
proactive_agent.socketio = socketio

manager = ManagerAgent(
    google_api_key=GOOGLE_API_KEY,
    mastodon_instance=(MASTODON_INSTANCE if MASTODON_TOKEN else None),
    mastodon_token=(MASTODON_TOKEN if MASTODON_TOKEN else None),
    socketio=socketio
)
manager.data_analyst = data_analyst
manager.agent_registry['data_analyst'] = data_analyst

running_threads = {}
paused_workflows = {}
user_sessions = {}

def initialize_session(session_id):
    """Initialize session with proper state tracking"""
    if session_id not in user_sessions:
        user_sessions[session_id] = {
            'analysis_completed': False,
            'strategy_completed': False,
            'content_created': False,
            'posted_to_platform': False,
            'csv_uploaded': False,
            'csv_path': None,
            'last_activity': time.time(),
            'analysis_context': {},
            'current_goal': "",
            'current_run_id': None,
            'analysis_prompted': False,
            'strategy_prompted': False,
            'content_prompted': False,
            'post_prompted': False,
            'stats_prompted': False,
            'last_suggestion_type': None,
            'last_suggestion_time': 0,
            'proactive_suggestions_sent': [],
            'suggestion_phases': {}
        }
    return user_sessions[session_id]

def should_emit_suggestion_for_phase(session_id, phase_name):
    """Check if a suggestion for this phase has already been sent"""
    session_data = user_sessions.get(session_id, {})
    suggestion_phases = session_data.get('suggestion_phases', {})
    
    current_time = time.time()
    last_phase_time = suggestion_phases.get(phase_name, 0)
    
    if current_time - last_phase_time < 120:
        print(f"[DEBUG] Phase '{phase_name}' already suggested {current_time - last_phase_time:.0f}s ago, skipping")
        return False
    
    return True

def mark_suggestion_sent(session_id, phase_name):
    """Mark that a suggestion was sent for this phase"""
    session_data = user_sessions.get(session_id, {})
    if not session_data:
        return
    
    session_data['suggestion_phases'][phase_name] = time.time()
    print(f"[DEBUG] Marked suggestion sent for phase: {phase_name}")

def emit_contextual_suggestion(sid, session_id, run_id):
    """
    ✅ ENHANCED: Emit ONLY the next contextually appropriate suggestion
    Prevents repetition and ensures smooth workflow progression
    """
    if not sid or not session_id:
        print(f"[DEBUG] Cannot emit suggestion: missing sid or session_id")
        return
    
    session_data = user_sessions.get(session_id, {})
    if not session_data:
        print(f"[DEBUG] Session not found: {session_id}")
        return
    
    try:
        # ✅ PHASE 1: Analysis Complete → Suggest Strategy or Recovery or Anomaly
        if (session_data.get('analysis_completed') and 
            not session_data.get('strategy_prompted') and
            should_emit_suggestion_for_phase(session_id, 'analysis_to_strategy')):
            
            print(f"🤖 [PHASE 1] Analysis complete → suggesting strategy options")
            
            socketio.emit('proactive_suggestion', {
                'message': '📊 Analysis complete! What would you like to do next?',
                'type': 'post_analysis',
                'priority': 'high',
                'run_id': run_id,
                'session_id': session_id,
                'options': [
                    {'label': '📈 Create Marketing Strategy', 'action': 'create_strategy'},
                    {'label': '🚨 Emergency Recovery Plan', 'action': 'create_recovery_plan'},
                    {'label': '🔍 Investigate Anomalies', 'action': 'investigate_anomalies'}
                ]
            }, room=sid)
            
            mark_suggestion_sent(session_id, 'analysis_to_strategy')
            print(f"✅ [PHASE 1 EMISSION] Sent post-analysis options to user")
            return
        
        # ✅ PHASE 2: Strategy Complete → Suggest Publishing Options
        if (session_data.get('strategy_completed') and 
            not session_data.get('post_prompted') and
            should_emit_suggestion_for_phase(session_id, 'strategy_to_post')):
            
            print(f"🤖 [PHASE 2] Strategy complete → suggesting posting options")
            
            socketio.emit('proactive_suggestion', {
                'message': '🎯 Your strategy is ready! Where would you like to post it?',
                'type': 'post_strategy',
                'priority': 'high',
                'run_id': run_id,
                'session_id': session_id,
                'options': [
                    {'label': '🔗 Post to LinkedIn', 'action': 'publish_linkedin'},
                    {'label': '🐘 Post to Mastodon', 'action': 'publish_mastodon'},
                    {'label': '🔄 Regenerate Content', 'action': 'regenerate_content'},
                    {'label': '✍️ I will post manually', 'action': 'manual_posting'}
                ]
            }, room=sid)
            
            mark_suggestion_sent(session_id, 'strategy_to_post')
            print(f"✅ [PHASE 2 EMISSION] Sent posting platform options to user")
            return
        
        # ✅ PHASE 3: Content Created → Suggest Publishing
        if (session_data.get('content_created') and 
            not session_data.get('posted_to_platform') and
            not session_data.get('post_prompted') and
            should_emit_suggestion_for_phase(session_id, 'content_to_platform')):
            
            print(f"🤖 [PHASE 3] Content created → suggesting platform publishing")
            
            socketio.emit('proactive_suggestion', {
                'message': '✨ Your content is ready! Ready to publish it now?',
                'type': 'publish_content',
                'priority': 'high',
                'run_id': run_id,
                'session_id': session_id,
                'options': [
                    {'label': '🚀 Publish to LinkedIn', 'action': 'publish_linkedin'},
                    {'label': '🐘 Publish to Mastodon', 'action': 'publish_mastodon'},
                    {'label': '🔄 Regenerate Content', 'action': 'regenerate_content'},
                    {'label': '💾 Save for Later', 'action': 'manual_posting'}
                ]
            }, room=sid)
            
            mark_suggestion_sent(session_id, 'content_to_platform')
            print(f"✅ [PHASE 3 EMISSION] Sent content publishing options to user")
            return
        
        # ✅ PHASE 4: Posted → Suggest Stats or Next Actions
        if (session_data.get('posted_to_platform') and 
            not session_data.get('stats_prompted') and
            should_emit_suggestion_for_phase(session_id, 'post_to_stats')):
            
            print(f"🤖 [PHASE 4] Posted → suggesting stats review or next actions")
            
            socketio.emit('proactive_suggestion', {
                'message': '📈 Your post is live! What would you like to do next?',
                'type': 'post_publishing',
                'priority': 'medium',
                'run_id': run_id,
                'session_id': session_id,
                'options': [
                    {'label': '📊 View Engagement Stats', 'action': 'view_stats'},
                    {'label': '🔍 Research Competitors', 'action': 'research_competitors'},
                    {'label': '📋 Create Another Campaign', 'action': 'new_campaign'},
                    {'label': '✅ All Done', 'action': 'complete'}
                ]
            }, room=sid)
            
            mark_suggestion_sent(session_id, 'post_to_stats')
            session_data['stats_prompted'] = True
            print(f"✅ [PHASE 4 EMISSION] Sent post-publishing options to user")
            return
        
        print(f"[DEBUG] No suitable suggestion phase at this time")
        
    except Exception as e:
        print(f"[ERROR] Error emitting contextual suggestion: {e}")
        import traceback
        traceback.print_exc()

def run_workflow_thread(sid, goal, data_df, session_id=None):
    try:
        print(f"[DEBUG] Thread start sid={sid} session={session_id}")
        session_data = initialize_session(session_id)
        
        if data_df is not None:
            session_data['csv_uploaded'] = True
            session_data['analysis_completed'] = False
            session_data['analysis_prompted'] = False
        
        session_data.update({
            'last_activity': time.time(),
            'current_goal': goal
        })

        for log_entry in manager.agent_log:
            socketio.emit('agent_log', {'message': log_entry}, to=sid)

        results = manager.run_workflow(goal, data_df)
        run_id = results.get('run_id')
        status = results.get('status')
        session_data['current_run_id'] = run_id
        print(f"[DEBUG] Workflow {run_id} status={status}")

        if status == 'conversational':
            socketio.emit('conversational_response', {
                'message': results.get('response'),
                'intent': results.get('intent'),
                'run_id': run_id
            }, to=sid)
            return

        if status == 'waiting_user_input':
            paused_workflows[run_id] = {
                'sid': sid, 'goal': goal,
                'data_df': data_df, 'results': results,
                'session_id': session_id
            }
            socketio.emit('workflow_paused', {
                'message': 'Workflow paused - waiting your response',
                'run_id': run_id
            }, to=sid)
            return

        # ✅ ENHANCED: After analysis, emit contextual suggestion
        if 'analysis_summary' in results:
            session_data['analysis_completed'] = True
            session_data['analysis_context'] = results.get('analysis_context', {})
            print(f"[DEBUG] Analysis completed for session {session_id}")
            
            print(f"🤖 [PROACTIVE] Analysis complete, emitting contextual suggestion...")
            time.sleep(0.5)
            emit_contextual_suggestion(sid, session_id, run_id)
        
        # ✅ ENHANCED: After strategy, emit contextual suggestion
        if 'content_strategy' in results and results['content_strategy']:
            session_data['strategy_completed'] = True
            session_data['strategy_prompted'] = True
            print(f"[DEBUG] Strategy completed for session {session_id}")
            
            print(f"🤖 [PROACTIVE] Strategy complete, emitting posting options...")
            time.sleep(0.5)
            emit_contextual_suggestion(sid, session_id, run_id)

        socketio.emit('workflow_complete', results, to=sid)

    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        socketio.emit('workflow_error', {'error': str(e), 'traceback': tb}, to=sid)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/run-agent-workflow', methods=['POST'])
def run_agent_workflow():
    if not SERPER_API_KEY or SERPER_API_KEY == "YOUR_SERPER_API_KEY":
        return jsonify({'error': 'Serper key not set'}), 500
    if not GOOGLE_API_KEY or GOOGLE_API_KEY == "YOUR_GOOGLE_API_KEY":
        return jsonify({'error': 'Google key not set'}), 500

    goal = request.form.get('goal', '').strip()
    session_id = request.form.get('session_id', f"session_{int(time.time())}")
    if not goal:
        return jsonify({'error': 'Goal required'}), 400

    data_df = None
    csv_temp_path = None
    data_file = request.files.get('data_file')
    if data_file and data_file.filename:
        csv_temp_path = os.path.join(tempfile.gettempdir(), f"{uuid.uuid4().hex}.csv")
        data_file.save(csv_temp_path)
        data_df = pd.read_csv(csv_temp_path)

    session_data = initialize_session(session_id)
    session_data.update({
        'csv_path': csv_temp_path,
        'last_activity': time.time(),
        'current_goal': goal
    })

    sid = request.form.get('sid')
    if not sid:
        results = manager.run_workflow(goal, data_df)
        return jsonify(results)
    else:
        thread = Thread(target=run_workflow_thread,
                        args=(sid, goal, data_df, session_id))
        thread.daemon = True
        thread.start()
        running_threads[sid] = thread
        return jsonify({'status': 'started', 'session_id': session_id})

@socketio.on('connect')
def connect():
    emit('system_message',
         {'message': 'Connected! Ready to analyze and strategize.'})

@socketio.on('check_proactive_suggestions')
def handle_proactive_check(data):
    """Handle frontend polling for proactive suggestions"""
    session_id = data.get('session_id')
    if not session_id or session_id not in user_sessions:
        print(f"[DEBUG] Invalid session_id: {session_id}")
        return
    
    session_data = user_sessions[session_id]
    session_data['last_activity'] = time.time()
    
    sid = request.sid
    run_id = session_data.get('current_run_id')
    
    if not run_id:
        print(f"[DEBUG] No active run_id for session {session_id}")
        return
    
    print(f"🔔 [Frontend Poll] Checking for contextual suggestions for session {session_id}")
    emit_contextual_suggestion(sid, session_id, run_id)

@socketio.on('user_feedback')
def handle_user_feedback(data):
    """Save user feedback to learning_feedback table"""
    try:
        interaction_id = data.get('interaction_id')
        user_query = data.get('user_query', '')
        system_response = data.get('system_response', '')
        user_satisfaction = int(data.get('user_satisfaction', 3))
        improvement_notes = data.get('improvement_notes', '')
        
        print(f"[DEBUG] Feedback received: id={interaction_id}, score={user_satisfaction}")
        
        memory_store.save_learning_feedback(
            interaction_id=interaction_id,
            user_query=user_query,
            system_response=system_response,
            user_satisfaction=user_satisfaction,
            improvement_notes=improvement_notes
        )
        
        emit('feedback_received', {'status': 'ok', 'message': 'Feedback saved successfully'})
        print(f"[DEBUG] Feedback saved to database")
        
    except Exception as e:
        print(f"[ERROR] Failed to save feedback: {e}")
        emit('feedback_received', {'status': 'error', 'message': str(e)})

@socketio.on('proactive_feedback')
def handle_proactive_feedback(data):
    """✅ COMPLETE FIX: Handle user clicking options from proactive suggestions"""
    session_id = data.get('session_id')
    stype = data.get('suggestion_type')
    resp = data.get('user_response')
    action = data.get('action')
    
    session_data = initialize_session(session_id)
    run_id = session_data.get('current_run_id')
    sid = request.sid

    print(f"[DEBUG] Proactive feedback: type={stype}, response={resp}, action={action}, sid={sid}")
    
    proactive_agent.learn_from_feedback(stype, resp, session_id)
    
    if resp and resp.lower() in ['yes', 'sure', 'ok', 'proceed', 'selected']:
        
        # ✅ POST-ANALYSIS ACTIONS
        if action == 'create_strategy':
            print(f"[DEBUG] User selected: Create Strategy")
            session_data['strategy_prompted'] = True
            socketio.emit('response_received', {
                'message': '🎯 Creating your marketing strategy...',
                'type': 'strategy_creation'
            }, room=sid)

            params = {
                'goal': session_data['current_goal'],
                'context': str(session_data.get('analysis_context', {})),
                'run_id': run_id,
                'manager_log_func': manager.log
            }

            try:
                result = manager.creative_strategist.run('generate_strategy', params, memory=mem_store)
                if result.get('status') == 'ok':
                    session_data['strategy_completed'] = True
                    
                    # ✅ Emit step_result so frontend can detect and display
                    socketio.emit('step_result', {
                        'run_id': run_id,
                        'step_id': 'strategy_creation',
                        'agent': 'creative_strategist',
                        'action': 'generate_strategy',
                        'status': 'done',
                        'result': result['result'],
                        'display_message': '💡 Marketing Strategy Complete'
                    }, room=sid)
                    
                    time.sleep(1)
                    emit_contextual_suggestion(sid, session_id, run_id)
            except Exception as e:
                print(f"[ERROR] Strategy creation failed: {e}")
                socketio.emit('workflow_error', {'error': str(e)}, room=sid)
        
        elif action == 'create_recovery_plan':
            print(f"[DEBUG] User selected: Emergency Recovery Plan")
            session_data['recovery_prompted'] = True
            socketio.emit('response_received', {
                'message': '🚨 Creating emergency recovery plan...',
                'type': 'recovery_plan'
            }, room=sid)

            params = {
                'goal': session_data['current_goal'],
                'context': str(session_data.get('analysis_context', {})),
                'run_id': run_id,
                'manager_log_func': manager.log,
                'urgent': True
            }
            try:
                result = manager.creative_strategist.run('create_recovery_plan', params, memory=mem_store)
                if result.get('status') == 'error':
                    params['goal'] = f"URGENT RECOVERY STRATEGY: {session_data['current_goal']}"
                    result = manager.creative_strategist.run('generate_strategy', params, memory=mem_store)

                if result.get('status') == 'ok':
                    session_data['strategy_completed'] = True
                    
                    # ✅ Emit step_result
                    socketio.emit('step_result', {
                        'run_id': run_id,
                        'step_id': 'recovery_plan',
                        'agent': 'creative_strategist',
                        'action': 'create_recovery_plan',
                        'status': 'done',
                        'result': result['result'],
                        'display_message': '🚨 Emergency Recovery Plan Complete'
                    }, room=sid)
                    
                    time.sleep(1)
                    emit_contextual_suggestion(sid, session_id, run_id)
            except Exception as e:
                print(f"[ERROR] Recovery plan failed: {e}")
                socketio.emit('workflow_error', {'error': str(e)}, room=sid)
        
        # ✅ NEW: investigate_anomalies handler (THIS WAS MISSING!)
        elif action == 'investigate_anomalies':
            print(f"[DEBUG] User selected: Investigate Anomalies")
            session_data['anomaly_prompted'] = True
            socketio.emit('response_received', {
                'message': '🔎 Investigating anomalies in your data...',
                'type': 'anomaly_investigation'
            }, room=sid)

            params = {
                'goal': session_data['current_goal'],
                'context': str(session_data.get('analysis_context', {})),
                'run_id': run_id,
                'manager_log_func': manager.log
            }
            try:
                # ✅ Call the correct action for anomaly detection
                result = manager.creative_strategist.run('investigate_anomalies', params, memory=mem_store)
                if result.get('status') == 'ok':
                    # ✅ Emit step_result so frontend can detect and display anomaly report
                    socketio.emit('step_result', {
                        'run_id': run_id,
                        'step_id': 'anomaly_investigation',
                        'agent': 'creative_strategist',
                        'action': 'investigate_anomalies',
                        'status': 'done',
                        'result': result['result'],
                        'display_message': '🕵️ Anomaly Investigation Complete'
                    }, room=sid)
                    
                    time.sleep(1)
                    emit_contextual_suggestion(sid, session_id, run_id)
            except Exception as e:
                print(f"[ERROR] Anomaly investigation failed: {e}")
                socketio.emit('workflow_error', {'error': str(e)}, room=sid)
        
        # ✅ POST-STRATEGY ACTIONS (PUBLISHING)
        elif action == 'publish_linkedin':
            print(f"[DEBUG] User selected: Publish to LinkedIn")
            session_data['post_prompted'] = True
            socketio.emit('response_received', {
                'message': '🔗 Publishing to LinkedIn...',
                'type': 'publishing'
            }, room=sid)

            try:
                # ✅ Resume execution with platform set to 'linkedin'
                manager.executor.resume_execution(run_id, 'linkedin')
                session_data['posted_to_platform'] = True
                time.sleep(1)
                emit_contextual_suggestion(sid, session_id, run_id)
            except Exception as e:
                print(f"[ERROR] LinkedIn publishing failed: {e}")
                socketio.emit('workflow_error', {'error': str(e)}, room=sid)
        
        elif action == 'publish_mastodon':
            print(f"[DEBUG] User selected: Publish to Mastodon")
            session_data['post_prompted'] = True
            socketio.emit('response_received', {
                'message': '🐘 Publishing to Mastodon...',
                'type': 'publishing'
            }, room=sid)

            try:
                # ✅ Resume execution with platform set to 'mastodon'
                manager.executor.resume_execution(run_id, 'mastodon')
                session_data['posted_to_platform'] = True
                time.sleep(1)
                emit_contextual_suggestion(sid, session_id, run_id)
            except Exception as e:
                print(f"[ERROR] Mastodon publishing failed: {e}")
                socketio.emit('workflow_error', {'error': str(e)}, room=sid)
        
        elif action == 'regenerate_content':
            print(f"[DEBUG] User selected: Regenerate Content")
            socketio.emit('response_received', {
                'message': '🔄 Regenerating content...',
                'type': 'regeneration'
            }, room=sid)

            try:
                manager.executor.resume_execution(run_id, 'regenerate')
                time.sleep(1)
                emit_contextual_suggestion(sid, session_id, run_id)
            except Exception as e:
                print(f"[ERROR] Regeneration failed: {e}")
                socketio.emit('workflow_error', {'error': str(e)}, room=sid)
        
        elif action == 'manual_posting':
            print(f"[DEBUG] User selected: Manual Posting")
            socketio.emit('response_received', {
                'message': '💾 Content saved. You can post manually anytime!',
                'type': 'manual_posting'
            }, room=sid)
            session_data['post_prompted'] = True
            session_data['posted_to_platform'] = True
            time.sleep(1)
            emit_contextual_suggestion(sid, session_id, run_id)
        
        # ✅ POST-PUBLISHING ACTIONS
        elif action == 'view_stats':
            print(f"[DEBUG] User selected: View Stats")
            socketio.emit('response_received', {
                'message': '📊 Fetching engagement stats from Mastodon...',
                'type': 'stats_view'
            }, room=sid)

            try:
                result = manager.mastodon_agent.analyze_and_suggest(limit=50)
                if result.get('status') == 'success':
                    # ✅ Emit proper step_result so frontend can detect and display stats
                    socketio.emit('step_result', {
                        'run_id': run_id,
                        'step_id': 'view_stats',
                        'agent': 'mastodon_agent',
                        'action': 'analyze_and_suggest',
                        'status': 'done',
                        'result': {
                            'analysis': result.get('analysis'),
                            'strategy': result.get('strategy')
                        },
                        'display_message': '📊 Mastodon Engagement Stats Ready'
                    }, room=sid)
            except Exception as e:
                print(f"[ERROR] Stats retrieval failed: {e}")
                socketio.emit('workflow_error', {'error': str(e)}, room=sid)
        
        elif action == 'research_competitors':
            print(f"[DEBUG] User selected: Research Competitors")
            socketio.emit('response_received', {
                'message': '🔍 Researching competitor strategies...',
                'type': 'competitor_research'
            }, room=sid)

            try:
                result = manager.google_ads_specialist.run('research_campaign', {
                    'goal': f"Competitor analysis for: {session_data['current_goal']}",
                    'run_id': run_id
                }, memory=mem_store)
                
                if result.get('status') == 'ok':
                    # ✅ Emit step_result
                    socketio.emit('step_result', {
                        'run_id': run_id,
                        'step_id': 'research_competitors',
                        'agent': 'google_ads_specialist',
                        'action': 'research_campaign',
                        'status': 'done',
                        'result': result.get('result'),
                        'display_message': '🔍 Competitor Research Complete'
                    }, room=sid)
            except Exception as e:
                print(f"[ERROR] Competitor research failed: {e}")
                socketio.emit('workflow_error', {'error': str(e)}, room=sid)
        
        elif action == 'new_campaign':
            print(f"[DEBUG] User selected: New Campaign")
            socketio.emit('response_received', {
                'message': '🆕 Ready for a new campaign! Please upload fresh data or provide a new goal.',
                'type': 'new_campaign_prompt'
            }, room=sid)
            session_data['analysis_completed'] = False
            session_data['strategy_completed'] = False
            session_data['content_created'] = False
            session_data['posted_to_platform'] = False
            session_data['strategy_prompted'] = False
            session_data['post_prompted'] = False
            session_data['stats_prompted'] = False
        
        elif action == 'complete':
            print(f"[DEBUG] User selected: Complete")
            socketio.emit('response_received', {
                'message': '✅ Great! Your campaign is complete. Feel free to start a new one anytime!',
                'type': 'completion'
            }, room=sid)
        
        else:
            print(f"[ERROR] Unhandled action: {action}")
            socketio.emit('response_received', {
                'message': f"Action '{action}' not yet supported.",
                'type': 'error'
            }, room=sid)

    elif resp and resp.lower() in ['no', 'not now', 'later', 'dismiss']:
        print(f"[DEBUG] User dismissed suggestion: {stype}")
        socketio.emit('response_received', {
            'message': 'No problem! Let me know when you\'re ready.',
            'type': 'dismissed'
        }, room=sid)

@socketio.on('user_response')
def handle_user_response(data):
    """Handle text input responses"""
    run_id = data.get('run_id')
    memory_key = data.get('memory_key')
    response = data.get('response')
    session_id = data.get('session_id')

    write_short(memory_key, response)
    session_data = initialize_session(session_id)

    if run_id in paused_workflows:
        paused_data = paused_workflows.pop(run_id)
        emit('workflow_resumed', {'message': f'Continuing with {response}...'})
        manager.executor.resume_execution(run_id, response)

# if __name__ == '__main__':
#     socketio.run(app, host='0.0.0.0', port=int(os.getenv('PORT', 5000)),
#                  debug=os.getenv('FLASK_DEBUG', 'True').lower() in ['true','1','yes'])

if __name__ == '__main__':
    print(">>> starting socketio.run")
    socketio.run(app, host='127.0.0.1', port=5000, debug=False)


