import modal
import os
import time
import uuid
from datetime import datetime

app = modal.App("getbrowser-api")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("playwright", "beautifulsoup4", "firebase-admin", "pyjwt")
    .run_commands("playwright install chromium")
)

# Firebase and authentication utilities
def log_request_to_firebase(user_id: str, api_key: str, function_name: str, compute_time: float, status: str):
    """Log API request to Firebase for billing"""
    try:
        import firebase_admin
        from firebase_admin import firestore, credentials
        import json
        
        # Initialize Firebase (in production, use proper service account)
        if not firebase_admin._apps:
            cred = credentials.Certificate({
                "type": "service_account",
                "project_id": "browserdev",
                # Add proper credentials in production
            })
            firebase_admin.initialize_app(cred)
        
        db = firestore.client()
        
        # Log the request
        doc_ref = db.collection('api_requests').document()
        doc_ref.set({
            'user_id': user_id,
            'api_key_hash': api_key[:8] + '...',  # Only store partial key
            'function_name': function_name,
            'compute_time_seconds': compute_time,
            'status': status,
            'timestamp': datetime.now(),
            'billing_amount': compute_time * 0.001  # $0.001 per second
        })
        
        # Update user usage
        user_ref = db.collection('users').document(user_id)
        user_ref.update({
            'total_compute_time': firestore.Increment(compute_time),
            'total_requests': firestore.Increment(1),
            'last_request': datetime.now()
        })
        
    except Exception as e:
        print(f"Failed to log request: {e}")

def validate_api_key(api_key: str) -> tuple[bool, str]:
    """Validate API key and return user_id"""
    try:
        import firebase_admin
        from firebase_admin import firestore
        
        if not firebase_admin._apps:
            return False, ""
            
        db = firestore.client()
        
        # Query for API key
        api_keys_ref = db.collection('api_keys')
        query = api_keys_ref.where('key', '==', api_key).where('active', '==', True).limit(1)
        results = query.get()
        
        if results:
            api_key_doc = results[0]
            return True, api_key_doc.get('user_id')
        
        return False, ""
    except Exception as e:
        print(f"API key validation failed: {e}")
        return False, ""

@app.function(
    image=image,
    memory=2048,
    cpu=2,
    timeout=300
)
def web_scrape_example(url: str = "https://example.com", task_type: str = "screenshot") -> dict:
    """
    Automate a web browser using Playwright to perform various tasks.
    
    Args:
        url: The URL to navigate to
        task_type: Type of task to perform ("screenshot", "scrape_text", "click_and_scrape")
    
    Returns:
        Dictionary with results of the automation task
    """
    from playwright.sync_api import sync_playwright
    import base64
    
    with sync_playwright() as p:
        # Launch browser
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={'width': 1280, 'height': 720},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )
        page = context.new_page()
        
        try:
            # Navigate to the URL
            page.goto(url, wait_until="networkidle")
            
            result = {"url": url, "task_type": task_type}
            
            if task_type == "screenshot":
                # Take a screenshot
                screenshot_bytes = page.screenshot(full_page=True)
                result["screenshot_base64"] = base64.b64encode(screenshot_bytes).decode()
                result["page_title"] = page.title()
                
            elif task_type == "scrape_text":
                # Extract text content
                result["page_title"] = page.title()
                result["text_content"] = page.inner_text("body")
                result["links"] = [{"text": link.inner_text(), "href": link.get_attribute("href")} 
                                for link in page.locator("a").all()[:10]]  # First 10 links
                
            elif task_type == "click_and_scrape":
                # Example: Click on first link and scrape the new page
                result["page_title"] = page.title()
                
                # Look for clickable elements
                links = page.locator("a").all()
                if links:
                    first_link = links[0]
                    link_text = first_link.inner_text()
                    link_href = first_link.get_attribute("href")
                    
                    result["clicked_element"] = {"text": link_text, "href": link_href}
                    
                    # Click the first link
                    first_link.click()
                    page.wait_for_load_state("networkidle")
                    
                    result["new_page_title"] = page.title()
                    result["new_page_url"] = page.url
                else:
                    result["error"] = "No clickable links found"
            
            result["status"] = "success"
            
        except Exception as e:
            result["status"] = "error"
            result["error"] = str(e)
            
        finally:
            browser.close()
            
        return result

@app.function(
    image=image,
    memory=2048,
    cpu=2,
    timeout=300
)
def form_automation_example(url: str = "https://httpbin.org/forms/post") -> dict:
    """
    Example of form automation using Playwright.
    Fills out a form and submits it.
    
    Args:
        url: The URL with a form to fill out
        
    Returns:
        Dictionary with results of the form submission
    """
    from playwright.sync_api import sync_playwright
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        
        try:
            page.goto(url, wait_until="networkidle")
            
            result = {"url": url, "task_type": "form_automation"}
            
            # Fill out form fields (example for httpbin form)
            if "httpbin.org/forms" in url:
                page.fill('input[name="custname"]', 'Test User')
                page.fill('input[name="custtel"]', '123-456-7890')
                page.fill('input[name="custemail"]', 'test@example.com')
                page.select_option('select[name="size"]', 'medium')
                page.check('input[name="topping"][value="bacon"]')
                page.fill('textarea[name="comments"]', 'This is a test automation')
                
                # Submit form
                page.click('input[type="submit"]')
                page.wait_for_load_state("networkidle")
                
                result["form_submitted"] = True
                result["response_url"] = page.url
                result["response_content"] = page.inner_text("body")
            else:
                # Generic form filling logic
                result["message"] = "Generic form automation not implemented for this URL"
            
            result["status"] = "success"
            
        except Exception as e:
            result["status"] = "error"
            result["error"] = str(e)
            
        finally:
            browser.close()
            
        return result

@app.function(
    image=image,
    memory=2048,
    cpu=2,
    timeout=300
)
def execute_playwright_script(script: str, record_session: bool = False, api_key: str = "") -> dict:
    """
    Execute custom Playwright code script with optional recording capability.
    
    Args:
        script: Python code string containing Playwright automation logic
        record_session: Whether to record the browser session as video (default: False)
        api_key: API key for authentication and billing
        
    Returns:
        Dictionary with results including video recording if enabled
    """
    start_time = time.time()
    
    # Validate API key
    if api_key:
        valid, user_id = validate_api_key(api_key)
        if not valid:
            return {
                "status": "error",
                "error": "Invalid API key",
                "billing_info": {"compute_time": 0, "cost": 0}
            }
    else:
        user_id = "anonymous"
    
    from playwright.sync_api import sync_playwright
    import base64
    import json
    import os
    import tempfile
    
    # Basic security validation
    dangerous_keywords = [
        'import os', 'import sys', 'import subprocess', 'exec(', 'eval(',
        '__import__', 'open(', 'file(', 'input(', 'raw_input(',
        'compile(', 'globals()', 'locals()', 'vars()', 'dir(',
        'getattr', 'setattr', 'delattr', 'hasattr'
    ]
    
    for keyword in dangerous_keywords:
        if keyword in script:
            return {
                "status": "error",
                "error": f"Script contains potentially dangerous keyword: {keyword}"
            }
    
    # Setup recording directory if needed
    record_dir = None
    if record_session:
        record_dir = tempfile.mkdtemp()
    
    # Execute the script in a controlled environment
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        
        # Create context with recording if enabled
        context_options = {
            'viewport': {'width': 1280, 'height': 720},
            'user_agent': "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        if record_session:
            context_options['record_video_dir'] = record_dir
            context_options['record_video_size'] = {'width': 1280, 'height': 720}
        
        context = browser.new_context(**context_options)
        page = context.new_page()
        
        try:
            # Create a controlled namespace for script execution
            script_globals = {
                'page': page,
                'context': context,
                'browser': browser,
                'p': p,
                'base64': base64,
                'json': json,
                'result': {}
            }
            
            # Execute the user's script
            exec(script, script_globals)
            
            # Get result from the script execution
            result = script_globals.get('result', {})
            
            # Add default success status if not set
            if 'status' not in result:
                result['status'] = 'success'
            
            # Handle recording if enabled
            if record_session:
                # Close page and context to finalize recording
                page.close()
                context.close()
                browser.close()
                
                # Process the video file
                video_files = [f for f in os.listdir(record_dir) if f.endswith('.webm')]
                if video_files:
                    video_path = os.path.join(record_dir, video_files[0])
                    try:
                        with open(video_path, 'rb') as video_file:
                            video_data = video_file.read()
                            video_base64 = base64.b64encode(video_data).decode()
                        
                        result['recording'] = {
                            'available': True,
                            'format': 'webm',
                            'size_bytes': len(video_data),
                            'video_base64': video_base64
                        }
                        
                        # Clean up temp files
                        os.remove(video_path)
                        os.rmdir(record_dir)
                        
                    except Exception as e:
                        result['recording'] = {
                            'available': False,
                            'error': f"Error processing video: {e}"
                        }
                else:
                    result['recording'] = {
                        'available': False,
                        'error': "No video file generated"
                    }
            else:
                browser.close()
                result['recording'] = {'available': False, 'reason': 'Recording disabled'}
            
            # Calculate billing
            end_time = time.time()
            compute_time = end_time - start_time
            cost = compute_time * 0.001  # $0.001 per second
            
            result['billing_info'] = {
                'compute_time_seconds': round(compute_time, 3),
                'cost_usd': round(cost, 6),
                'user_id': user_id
            }
            
            # Log to Firebase for billing
            if api_key:
                log_request_to_firebase(user_id, api_key, 'execute_playwright_script', compute_time, 'success')
                
            return result
            
        except Exception as e:
            if record_session and record_dir:
                try:
                    # Clean up on error
                    video_files = [f for f in os.listdir(record_dir) if f.endswith('.webm')]
                    for video_file in video_files:
                        os.remove(os.path.join(record_dir, video_file))
                    os.rmdir(record_dir)
                except:
                    pass
            
            browser.close()
            
            # Calculate billing for failed requests too
            end_time = time.time()
            compute_time = end_time - start_time
            cost = compute_time * 0.001
            
            # Log failed request
            if api_key:
                log_request_to_firebase(user_id, api_key, 'execute_playwright_script', compute_time, 'error')
            
            return {
                "status": "error",
                "error": str(e),
                "error_type": type(e).__name__,
                "recording": {"available": False, "reason": "Script execution failed"},
                "billing_info": {
                    "compute_time_seconds": round(compute_time, 3),
                    "cost_usd": round(cost, 6),
                    "user_id": user_id
                }
            }

@app.function(
    image=image,
    memory=2048,
    cpu=2,
    timeout=300
)
def search_automation_example(search_query: str = "Modal Labs", search_engine: str = "duckduckgo") -> dict:
    """
    Example of search automation using Playwright.
    Performs a search and extracts results.
    
    Args:
        search_query: The query to search for
        search_engine: Search engine to use ("duckduckgo" supported)
        
    Returns:
        Dictionary with search results
    """
    from playwright.sync_api import sync_playwright
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        
        try:
            result = {"search_query": search_query, "search_engine": search_engine}
            
            if search_engine == "duckduckgo":
                page.goto("https://duckduckgo.com", wait_until="networkidle")
                
                # Perform search
                page.fill('input[name="q"]', search_query)
                page.press('input[name="q"]', 'Enter')
                page.wait_for_load_state("networkidle")
                
                # Extract search results
                results = []
                result_elements = page.locator('[data-testid="result"]').all()[:5]  # First 5 results
                
                for element in result_elements:
                    try:
                        title_element = element.locator('h2 a').first
                        title = title_element.inner_text() if title_element else "No title"
                        link = title_element.get_attribute("href") if title_element else ""
                        
                        snippet_element = element.locator('[data-result="snippet"]').first
                        snippet = snippet_element.inner_text() if snippet_element else "No snippet"
                        
                        results.append({
                            "title": title,
                            "link": link,
                            "snippet": snippet
                        })
                    except Exception as e:
                        continue
                
                result["results"] = results
                result["total_results_found"] = len(results)
            
            result["status"] = "success"
            
        except Exception as e:
            result["status"] = "error"
            result["error"] = str(e)
            
        finally:
            browser.close()
            
        return result

# Web endpoint to trigger automation via HTTP
@app.function()
@modal.asgi_app()
def web_api():
    from fastapi import FastAPI, HTTPException
    from pydantic import BaseModel
    
    api = FastAPI(title="Playwright Automation API")
    
    class AutomationRequest(BaseModel):
        url: str
        task_type: str = "screenshot"
    
    class SearchRequest(BaseModel):
        query: str
        search_engine: str = "duckduckgo"
    
    class ScriptRequest(BaseModel):
        script: str
        record_session: bool = False
        api_key: str = ""
    
    @api.get("/")
    def root():
        return {"message": "Playwright Automation API", "endpoints": ["/scrape", "/form", "/search", "/execute"]}
    
    @api.post("/scrape")
    def scrape_endpoint(request: AutomationRequest):
        try:
            result = web_scrape_example.remote(request.url, request.task_type)
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    @api.post("/form")
    def form_endpoint(request: AutomationRequest):
        try:
            result = form_automation_example.remote(request.url)
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    @api.post("/search")
    def search_endpoint(request: SearchRequest):
        try:
            result = search_automation_example.remote(request.query, request.search_engine)
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    @api.post("/execute")
    def execute_script_endpoint(request: ScriptRequest):
        try:
            result = execute_playwright_script.remote(request.script, request.record_session, request.api_key)
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    return api

@app.function(
    image=image,
    memory=2048,
    cpu=2,
    timeout=600
)
def interactive_playwright_executor():
    """
    Interactive Playwright script executor that prompts for new scripts on each run.
    Includes browser session recording capability.
    """
    from playwright.sync_api import sync_playwright
    import base64
    import json
    import os
    import tempfile
    
    print("🎭 Interactive Playwright Script Executor with Recording")
    print("=" * 60)
    
    # Ask user if they want to record the session
    print("🎥 Do you want to record this browser session? (y/n): ", end="")
    try:
        record_choice = input().lower().strip()
        should_record = record_choice in ['y', 'yes', '1', 'true']
    except EOFError:
        should_record = False
    
    print(f"📹 Recording: {'✅ Enabled' if should_record else '❌ Disabled'}")
    
    with sync_playwright() as p:
        # Setup recording directory if needed
        record_dir = None
        if should_record:
            record_dir = tempfile.mkdtemp()
            print(f"📁 Recording directory: {record_dir}")
        
        browser = p.chromium.launch(headless=True)
        
        # Create context with recording if enabled
        context_options = {
            'viewport': {'width': 1280, 'height': 720},
            'user_agent': "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        if should_record:
            context_options['record_video_dir'] = record_dir
            context_options['record_video_size'] = {'width': 1280, 'height': 720}
        
        context = browser.new_context(**context_options)
        page = context.new_page()
        
        try:
            while True:
                print("\n📝 Enter your Playwright script (or 'exit' to quit):")
                print("Available variables: page, context, browser, p, base64, json, result")
                print("Example: page.goto('https://example.com'); result['title'] = page.title()")
                print("-" * 50)
                
                # Get multiline input
                script_lines = []
                print("Enter script (press Enter twice to execute):")
                while True:
                    try:
                        line = input()
                        if line.strip() == "" and script_lines:
                            break
                        if line.strip().lower() == 'exit':
                            return "Interactive session ended."
                        script_lines.append(line)
                    except EOFError:
                        break
                
                script = '\n'.join(script_lines)
                
                if not script.strip():
                    continue
                
                print(f"\n🚀 Executing script...")
                print("-" * 30)
                
                # Basic security validation
                dangerous_keywords = [
                    'import os', 'import sys', 'import subprocess', 'exec(', 'eval(',
                    '__import__', 'open(', 'file(', 'input(', 'raw_input(',
                    'compile(', 'globals()', 'locals()', 'vars()', 'dir(',
                    'getattr', 'setattr', 'delattr', 'hasattr'
                ]
                
                is_dangerous = False
                for keyword in dangerous_keywords:
                    if keyword in script:
                        print(f"❌ Script contains potentially dangerous keyword: {keyword}")
                        is_dangerous = True
                        break
                
                if is_dangerous:
                    continue
                
                # Execute the script
                try:
                    script_globals = {
                        'page': page,
                        'context': context,
                        'browser': browser,
                        'p': p,
                        'base64': base64,
                        'json': json,
                        'result': {}
                    }
                    
                    exec(script, script_globals)
                    
                    result = script_globals.get('result', {})
                    
                    print("✅ Script executed successfully!")
                    if result:
                        print(f"📊 Result: {json.dumps(result, indent=2)}")
                    else:
                        print("ℹ️  No result returned (use 'result' dict to store output)")
                        
                    # Show current page info
                    try:
                        print(f"🌐 Current page: {page.url}")
                        print(f"📄 Page title: {page.title()}")
                    except Exception as e:
                        print(f"ℹ️  Page info unavailable: {e}")
                        
                except Exception as e:
                    print(f"❌ Script error: {e}")
                    print(f"Error type: {type(e).__name__}")
                
        finally:
            # Save and encode video if recording was enabled
            if should_record:
                print("\n🎬 Finalizing recording...")
                page.close()
                context.close()
                browser.close()
                
                # Find the video file
                video_files = [f for f in os.listdir(record_dir) if f.endswith('.webm')]
                if video_files:
                    video_path = os.path.join(record_dir, video_files[0])
                    try:
                        with open(video_path, 'rb') as video_file:
                            video_data = video_file.read()
                            video_base64 = base64.b64encode(video_data).decode()
                        
                        print(f"📹 Recording saved! Size: {len(video_data)} bytes")
                        print(f"🎥 Video base64 preview: {video_base64[:100]}...")
                        
                        # Optionally save to a known location or return
                        result = {
                            "recording_available": True,
                            "video_size_bytes": len(video_data),
                            "video_base64": video_base64,
                            "recording_format": "webm"
                        }
                        
                        print(f"✅ Recording result: {json.dumps({k: v for k, v in result.items() if k != 'video_base64'}, indent=2)}")
                        
                    except Exception as e:
                        print(f"❌ Error processing video: {e}")
                        
                    # Clean up temp directory
                    try:
                        os.remove(video_path)
                        os.rmdir(record_dir)
                    except:
                        pass
                else:
                    print("⚠️  No video file found in recording directory")
            else:
                browser.close()
            
            print("🔚 Browser session closed.")

if __name__ == "__main__":
    # Example usage when running locally
    with modal.enable_output():
        print("Testing web scraping...")
        result = web_scrape_example.remote("https://example.com", "scrape_text")
        print(result)