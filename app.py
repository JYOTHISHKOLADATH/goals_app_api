from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, field_validator
from datetime import datetime, timedelta, date
from typing import List, Optional
import sqlite3
import json
import os
import requests
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

app = FastAPI(title="AI Todo List Generator", version="1.0.0")

# CORS middleware for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Google AI Studio Gemini API configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"

# Simple SQLite setup for prototype
def init_db():
    conn = sqlite3.connect('todos.db', check_same_thread=False)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            deadline DATE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed BOOLEAN DEFAULT FALSE
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS todos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            goal_id INTEGER,
            title TEXT NOT NULL,
            description TEXT,
            priority INTEGER DEFAULT 1,
            estimated_hours REAL,
            due_date DATE,
            completed BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (goal_id) REFERENCES goals (id)
        )
    ''')
    
    conn.commit()
    conn.close()

# Initialize database
init_db()

app = FastAPI(title="AI Todo List Generator", version="1.0.0")

# Pydantic models
class GoalCreate(BaseModel):
    title: str
    description: Optional[str] = None
    deadline: str  # ISO format date (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS)
    
    @field_validator('deadline')
    @classmethod
    def validate_deadline(cls, v):
        try:
            # Try parsing as date first (YYYY-MM-DD)
            if 'T' not in v:
                datetime.strptime(v, '%Y-%m-%d')
            else:
                # Parse as datetime (YYYY-MM-DDTHH:MM:SS)
                datetime.fromisoformat(v.replace('Z', '+00:00'))
            return v
        except ValueError:
            raise ValueError('Deadline must be in YYYY-MM-DD or ISO datetime format')
    
    @field_validator('title')
    @classmethod
    def validate_title(cls, v):
        if not v.strip():
            raise ValueError('Title cannot be empty')
        return v.strip()
    
class TodoItem(BaseModel):
    id: int
    title: str
    description: Optional[str]
    priority: int
    estimated_hours: Optional[float]
    due_date: Optional[str]
    completed: bool

class Goal(BaseModel):
    id: int
    title: str
    description: Optional[str]
    deadline: str
    created_at: str
    completed: bool
    todos: List[TodoItem] = []

# Thread-safe database helper
def get_db():
    conn = sqlite3.connect('todos.db', check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()

# AI Todo Generation
async def generate_todos_with_ai(goal_title: str, goal_description: str, deadline: str) -> List[dict]:
    """Generate todo items using Gemini 2.0 Flash via Google AI Studio"""
    
    # Calculate days until deadline
    try:
        if 'T' not in deadline:
            # Parse as date only (YYYY-MM-DD)
            deadline_date = datetime.strptime(deadline, '%Y-%m-%d')
        else:
            # Parse as datetime
            deadline_date = datetime.fromisoformat(deadline.replace('Z', '+00:00'))
    except ValueError:
        deadline_date = datetime.now() + timedelta(days=30)  # Default fallback
    
    days_until_deadline = max(1, (deadline_date - datetime.now()).days)
    
    prompt = f"""
    Create a detailed todo list for achieving this goal:
    
    Goal: {goal_title}
    Description: {goal_description or 'No additional description'}
    Deadline: {deadline} ({days_until_deadline} days from now)
    
    Generate 5-15 actionable todo items that will help achieve this goal within the timeframe.
    For each todo item, provide:
    - title: Clear, actionable task (max 100 chars)
    - description: Brief explanation of what needs to be done
    - priority: 1 (low), 2 (medium), or 3 (high)
    - estimated_hours: Realistic time estimate in hours
    - days_from_now: When this task should be completed (0 = today, 1 = tomorrow, etc.)
    
    Consider the timeline and break down complex tasks into smaller, manageable steps.
    Prioritize tasks logically and distribute them across the available time.
    
    Respond with valid JSON array format:
    [
        {{
            "title": "Task title",
            "description": "Task description", 
            "priority": 2,
            "estimated_hours": 1.5,
            "days_from_now": 0
        }}
    ]
    """
    
    try:
        headers = {
            "Content-Type": "application/json",
            "X-goog-api-key": GEMINI_API_KEY
        }
        
        # Combine system and user messages for Gemini
        full_prompt = f"""You are a productivity expert who creates detailed, actionable todo lists. 

CRITICAL: You must respond with ONLY a valid JSON array. Do not include any explanatory text, markdown formatting, or code blocks. Start your response with [ and end with ].

{prompt}

Remember: Respond with ONLY the JSON array, nothing else."""
        
        data = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": full_prompt
                        }
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.3,  # Lower temperature for more consistent JSON
                "maxOutputTokens": 2000,
                "topP": 0.8,
                "topK": 40
            },
            "safetySettings": [
                {
                    "category": "HARM_CATEGORY_HARASSMENT",
                    "threshold": "BLOCK_MEDIUM_AND_ABOVE"
                },
                {
                    "category": "HARM_CATEGORY_HATE_SPEECH", 
                    "threshold": "BLOCK_MEDIUM_AND_ABOVE"
                }
            ]
        }
        
        response = requests.post(GEMINI_URL, headers=headers, json=data)
        response.raise_for_status()
        
        response_content = response.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        
        # Enhanced JSON cleaning and validation
        def clean_and_parse_json(content):
            # Remove markdown code blocks
            if content.startswith('```json'):
                content = content[7:]
            elif content.startswith('```'):
                content = content[3:]
            
            if content.endswith('```'):
                content = content[:-3]
            
            # Remove any leading/trailing whitespace
            content = content.strip()
            
            # Try to find JSON array if response has extra text
            import re
            json_match = re.search(r'\[.*\]', content, re.DOTALL)
            if json_match:
                content = json_match.group()
            
            # Validate and parse JSON
            try:
                return json.loads(content)
            except json.JSONDecodeError as e:
                print(f"JSON parsing error: {e}")
                print(f"Content: {content[:200]}...")
                raise
        
        todos_data = clean_and_parse_json(response_content)
        
        # Validate AI response structure
        def validate_ai_todos(todos):
            if not isinstance(todos, list):
                raise ValueError("AI response must be a list")
            
            for i, todo in enumerate(todos):
                if not isinstance(todo, dict):
                    raise ValueError(f"Todo {i} must be a dictionary")
                
                required_fields = ['title', 'priority', 'estimated_hours']
                for field in required_fields:
                    if field not in todo:
                        raise ValueError(f"Todo {i} missing required field: {field}")
                
                # Validate data types
                if not isinstance(todo['title'], str) or not todo['title'].strip():
                    raise ValueError(f"Todo {i} title must be a non-empty string")
                
                if not isinstance(todo['priority'], (int, float)) or todo['priority'] < 1 or todo['priority'] > 3:
                    raise ValueError(f"Todo {i} priority must be 1, 2, or 3")
                
                if not isinstance(todo['estimated_hours'], (int, float)) or todo['estimated_hours'] <= 0:
                    raise ValueError(f"Todo {i} estimated_hours must be positive number")
            
            return todos
        
        todos_data = validate_ai_todos(todos_data)
        
        # Process and validate the generated todos
        processed_todos = []
        for todo in todos_data:
            due_date = datetime.now() + timedelta(days=todo.get('days_from_now', 0))
            processed_todos.append({
                'title': todo['title'][:100],  # Limit title length
                'description': todo.get('description', ''),
                'priority': max(1, min(3, todo.get('priority', 2))),  # Ensure priority is 1-3
                'estimated_hours': max(0.25, todo.get('estimated_hours', 1)),  # Minimum 15 minutes
                'due_date': due_date.isoformat()
            })
            
        return processed_todos
        
    except json.JSONDecodeError as e:
        print(f"JSON parsing error: {e}")
        print(f"Raw AI response: {response_content[:500]}...")
        # Enhanced fallback: return smart todo structure based on goal
    except requests.RequestException as e:
        print(f"API request error: {e}")
        # Enhanced fallback: return smart todo structure based on goal
    except Exception as e:
        print(f"AI generation error: {e}")
        # Enhanced fallback: return smart todo structure based on goal
        base_tasks = [
            {
                'title': f'Plan and research: {goal_title}',
                'description': f'Create a detailed plan and gather resources for {goal_title}',
                'priority': 3,
                'estimated_hours': 2.0,
                'due_date': datetime.now().isoformat()
            },
            {
                'title': f'Start working on: {goal_title}',
                'description': 'Begin the first steps toward achieving your goal',
                'priority': 3,
                'estimated_hours': 3.0,
                'due_date': (datetime.now() + timedelta(days=1)).isoformat()
            },
            {
                'title': f'Review progress on: {goal_title}',
                'description': 'Assess what has been accomplished and adjust plan if needed',
                'priority': 2,
                'estimated_hours': 1.0,
                'due_date': (datetime.now() + timedelta(days=days_until_deadline//2)).isoformat()
            },
            {
                'title': f'Complete: {goal_title}',
                'description': 'Finish the final steps and achieve your goal',
                'priority': 3,
                'estimated_hours': 4.0,
                'due_date': (datetime.now() + timedelta(days=max(1, days_until_deadline-1))).isoformat()
            }
        ]
        
        return base_tasks

# API Endpoints
@app.post("/goals", response_model=Goal)
async def create_goal(goal: GoalCreate, db = Depends(get_db)):
    """Create a new goal and generate AI-powered todo list"""
    
    cursor = db.cursor()
    
    # Insert goal
    cursor.execute(
        "INSERT INTO goals (title, description, deadline) VALUES (?, ?, ?)",
        (goal.title, goal.description, goal.deadline)
    )
    goal_id = cursor.lastrowid
    
    # Generate todos with AI
    ai_todos = await generate_todos_with_ai(goal.title, goal.description or "", goal.deadline)
    
    # Insert generated todos
    for todo in ai_todos:
        cursor.execute(
            """INSERT INTO todos (goal_id, title, description, priority, estimated_hours, due_date) 
               VALUES (?, ?, ?, ?, ?, ?)""",
            (goal_id, todo['title'], todo['description'], todo['priority'], 
             todo['estimated_hours'], todo['due_date'])
        )
    
    db.commit()
    
    # Return the created goal with todos
    return await get_goal(goal_id, db)

@app.get("/goals", response_model=List[Goal])
async def list_goals(db = Depends(get_db)):
    """Get all goals with their todos"""
    cursor = db.cursor()
    cursor.execute("SELECT * FROM goals ORDER BY created_at DESC")
    goals = cursor.fetchall()
    
    result = []
    for goal_row in goals:
        goal_dict = dict(goal_row)
        
        # Get todos for this goal
        cursor.execute("SELECT * FROM todos WHERE goal_id = ? ORDER BY priority DESC, due_date ASC", (goal_dict['id'],))
        todos = cursor.fetchall()
        
        goal_dict['todos'] = [dict(todo) for todo in todos]
        result.append(Goal(**goal_dict))
    
    return result

@app.get("/goals/{goal_id}", response_model=Goal)
async def get_goal(goal_id: int, db = Depends(get_db)):
    """Get a specific goal with its todos"""
    cursor = db.cursor()
    cursor.execute("SELECT * FROM goals WHERE id = ?", (goal_id,))
    goal_row = cursor.fetchone()
    
    if not goal_row:
        raise HTTPException(status_code=404, detail="Goal not found")
    
    goal_dict = dict(goal_row)
    
    # Get todos for this goal
    cursor.execute("SELECT * FROM todos WHERE goal_id = ? ORDER BY priority DESC, due_date ASC", (goal_id,))
    todos = cursor.fetchall()
    
    goal_dict['todos'] = [dict(todo) for todo in todos]
    return Goal(**goal_dict)

@app.put("/todos/{todo_id}/complete")
async def toggle_todo_completion(todo_id: int, db = Depends(get_db)):
    """Toggle todo completion status"""
    cursor = db.cursor()
    cursor.execute("SELECT completed FROM todos WHERE id = ?", (todo_id,))
    todo = cursor.fetchone()
    
    if not todo:
        raise HTTPException(status_code=404, detail="Todo not found")
    
    new_status = not todo['completed']
    cursor.execute("UPDATE todos SET completed = ? WHERE id = ?", (new_status, todo_id))
    db.commit()
    
    return {"id": todo_id, "completed": new_status}

@app.delete("/goals/{goal_id}")
async def delete_goal(goal_id: int, db = Depends(get_db)):
    """Delete a goal and all its todos"""
    cursor = db.cursor()
    cursor.execute("DELETE FROM todos WHERE goal_id = ?", (goal_id,))
    cursor.execute("DELETE FROM goals WHERE id = ?", (goal_id,))
    db.commit()
    
    return {"message": "Goal deleted successfully"}

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "message": "AI Todo List Generator API", 
        "version": "1.0.0",
        "docs": "/docs"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)