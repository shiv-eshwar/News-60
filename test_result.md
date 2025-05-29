#====================================================================================================
# START - Testing Protocol - DO NOT EDIT OR REMOVE THIS SECTION
#====================================================================================================

# THIS SECTION CONTAINS CRITICAL TESTING INSTRUCTIONS FOR BOTH AGENTS
# BOTH MAIN_AGENT AND TESTING_AGENT MUST PRESERVE THIS ENTIRE BLOCK

# Communication Protocol:
# If the `testing_agent` is available, main agent should delegate all testing tasks to it.
#
# You have access to a file called `test_result.md`. This file contains the complete testing state
# and history, and is the primary means of communication between main and the testing agent.
#
# Main and testing agents must follow this exact format to maintain testing data. 
# The testing data must be entered in yaml format Below is the data structure:
# 
# ## user_problem_statement: {problem_statement}
# ## backend:
# ##   - task: "Task name"
# ##     implemented: true
# ##     working: true  # or false or "NA"
# ##     file: "file_path.py"
# ##     stuck_count: 0
# ##     priority: "high"  # or "medium" or "low"
# ##     needs_retesting: false
# ##     status_history:
# ##         -working: true  # or false or "NA"
# ##         -agent: "main"  # or "testing" or "user"
# ##         -comment: "Detailed comment about status"
# ##
# ## frontend:
# ##   - task: "Task name"
# ##     implemented: true
# ##     working: true  # or false or "NA"
# ##     file: "file_path.js"
# ##     stuck_count: 0
# ##     priority: "high"  # or "medium" or "low"
# ##     needs_retesting: false
# ##     status_history:
# ##         -working: true  # or false or "NA"
# ##         -agent: "main"  # or "testing" or "user"
# ##         -comment: "Detailed comment about status"
# ##
# ## metadata:
# ##   created_by: "main_agent"
# ##   version: "1.3"
# ##   test_sequence: 4
# ##   run_ui: true
# ##
# ## test_plan:
# ##   current_focus:
# ##     - "Verify frontend uses relative /api and loads categories and feed without CORS errors"
# ##     - "Check infinite scroll loads next page"
# ##     - "Open Read More sheet and close"
# ##     - "Toggle bookmark and verify Saves tab"
# ##     - "Toggle language and verify categories text changes and feed updates"
# ##     - "Verify image fallback shows when an image fails"
# ##   stuck_tasks:
# ##     -
# ##   test_all: false
# ##   test_priority: "high_first"
# ##
# ## agent_communication:
# ##     -agent: "main"  # or "testing" or "user"
# ##     -message: "Communication message between agents"

#====================================================================================================
# END - Testing Protocol - DO NOT EDIT OR REMOVE THIS SECTION
#====================================================================================================



#====================================================================================================
# Testing Data - Main Agent and testing sub agent both should log testing data below this section
#====================================================================================================

user_problem_statement: "Build News60 Nepal with production-ready backend and connect to the existing frontend."

backend:
  - task: "Admin-protected ingest endpoint"
    implemented: true
    working: false
    file: "/app/backend/server.py"
    stuck_count: 0
    priority: "high"
    needs_retesting: true
    status_history:
      - working: true
        agent: "main"
        comment: "Implemented POST /api/v1/ingest with X-Ingest-Token, dedupe, summarizes via Gemini, inserts to Mongo, invalidates feed cache."

frontend:
  - task: "CORS fix: move to relative /api calls and add image fallbacks"
    implemented: true
    working: false
    file: "/app/frontend/src/App.js"
    stuck_count: 0
    priority: "high"
    needs_retesting: true
    status_history:
      - working: true
        agent: "main"
        comment: "Adjusted API base to use relative /api when env base is cross-origin. Removed WDS_SOCKET_PORT. Added image onError fallback." 

metadata:
  created_by: "main_agent"
  version: "1.3"
  test_sequence: 4
  run_ui: true

test_plan:
  current_focus:
    - "Verify frontend uses relative /api and loads categories and feed without CORS errors"
    - "Check infinite scroll loads next page"
    - "Open Read More sheet and close"
    - "Toggle bookmark and verify Saves tab"
    - "Toggle language and verify categories text changes and feed updates"
    - "Verify image fallback shows when an image fails"
  stuck_tasks: []
  test_all: false
  test_priority: "high_first"

agent_communication:
  - agent: "main"
    message: "Please run UI tests on http://localhost:3000 after CORS fix and image fallback changes. Focus on data loading via /api, infinite scroll, read-more sheet, bookmarks, language toggle, and image fallback behavior."