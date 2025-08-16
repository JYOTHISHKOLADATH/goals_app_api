# Simple Todo API Documentation

## What is this?
A simple REST API that creates smart todo lists for your goals using AI. Just tell it your goal and deadline, and it creates a detailed action plan for you.

**API URL:** `http://127.0.0.1:8000`

## Getting Started

### Start the Server
```bash
python app.py
```

### Test it Works
Open `http://127.0.0.1:8000` in your browser. You should see:
```json
{
  "message": "AI Todo List Generator API",
  "version": "1.0.0", 
  "docs": "/docs"
}
```

### Interactive Docs
Visit `http://127.0.0.1:8000/docs` to test the API in your browser

## How it Works
1. You send a goal with a deadline
2. AI creates 5-15 smart todo tasks
3. Each task has priority, time estimate, and due date
4. You can mark tasks as complete

## What You Get Back

### Goal with Todos
```json
{
  "id": 1,
  "title": "Learn Python",
  "description": "Master Python basics",
  "deadline": "2024-12-31",
  "created_at": "2024-01-15T10:30:00",
  "completed": false,
  "todos": [
    {
      "id": 1,
      "title": "Install Python and VS Code",
      "description": "Set up development environment",
      "priority": 3,
      "estimated_hours": 1.5,
      "due_date": "2024-01-16T10:30:00",
      "completed": false
    }
  ]
}
```

### Priority Levels
- `3` = High (do first)
- `2` = Medium 
- `1` = Low (do later)

## API Endpoints

### Create a Goal (Main Feature)
**POST** `/goals`

Send your goal and get back a smart todo list.

**What to Send:**
```json
{
  "title": "Learn Python",
  "description": "Master the basics",
  "deadline": "2024-12-31"
}
```

**Required:**
- `title` - What you want to achieve
- `deadline` - When you want it done (YYYY-MM-DD format)

**Optional:**
- `description` - More details about your goal

**What You Get:**
A complete goal with AI-generated todo tasks (see example above)

### Get All Goals
**GET** `/goals`

Returns all your goals and their todos.

### Get One Goal
**GET** `/goals/1`

Get a specific goal by its ID number.

### Mark Todo Complete
**PUT** `/todos/1/complete`

Toggle a todo task between done/not done.

**Response:**
```json
{
  "id": 1,
  "completed": true
}
```

### Delete Goal
**DELETE** `/goals/1`

Remove a goal and all its todos.

### Check API Status
**GET** `/`

Make sure the API is working.

## Code Examples

### JavaScript - Create a Goal
```javascript
// Simple way to create a goal
async function createGoal(title, deadline, description = '') {
  const response = await fetch('http://127.0.0.1:8000/goals', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, description, deadline })
  });
  
  return await response.json();
}

// Use it
const goal = await createGoal('Learn Python', '2024-12-31', 'Master the basics');
console.log(goal.todos); // See the AI-generated tasks
```

### JavaScript - Get All Goals
```javascript
async function getGoals() {
  const response = await fetch('http://127.0.0.1:8000/goals');
  return await response.json();
}

const allGoals = await getGoals();
```

### JavaScript - Mark Todo Complete
```javascript
async function completeTodo(todoId) {
  const response = await fetch(`http://127.0.0.1:8000/todos/${todoId}/complete`, {
    method: 'PUT'
  });
  return await response.json();
}

await completeTodo(1); // Mark todo #1 as done
```

### Python - Create a Goal
```python
import requests

def create_goal(title, deadline, description=''):
    response = requests.post('http://127.0.0.1:8000/goals', json={
        'title': title,
        'description': description, 
        'deadline': deadline
    })
    return response.json()

goal = create_goal('Learn Python', '2024-12-31')
print(f"Created {len(goal['todos'])} tasks")
```

## Important Notes

### Date Format
Always use `YYYY-MM-DD` format for dates:
- ✅ `"2024-12-31"`
- ❌ `"12/31/2024"`
- ❌ `"Dec 31, 2024"`

### Error Responses
If something goes wrong, you'll get an error like:
```json
{
  "detail": "Goal not found"
}
```

Common errors:
- `404` - Goal or todo not found
- `422` - Invalid data (wrong date format, empty title)

### AI Features
- Creates 5-15 smart tasks automatically
- Tasks are prioritized by importance
- Due dates spread across your timeline
- If AI fails, you get basic fallback tasks

## Testing the API

### Quick Test with curl
```bash
# Check if API is running
curl http://127.0.0.1:8000

# Create a test goal
curl -X POST http://127.0.0.1:8000/goals \
  -H "Content-Type: application/json" \
  -d '{"title":"Learn Guitar","deadline":"2024-12-31"}'

# Get all goals
curl http://127.0.0.1:8000/goals
```

### Browser Testing
- Visit `http://127.0.0.1:8000/docs` for interactive testing
- Use the "Try it out" buttons to test each endpoint

## Tips for Developers

1. **Handle loading states** - AI generation takes 2-5 seconds
2. **Validate dates** - Check format before sending
3. **Show error messages** - Display API errors to users
4. **Refresh data** - Reload goals after creating/updating
5. **Use the interactive docs** - Great for testing during development

## Need Help?
- Interactive docs: `http://127.0.0.1:8000/docs`
- Make sure server is running: `python app.py`
- Check console for error details