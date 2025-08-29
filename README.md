# GetBrowser Modal API

Browser automation API powered by Modal and Playwright with billing integration.

## Features

- ⚡ **Serverless**: Runs on Modal's serverless platform
- 🎭 **Playwright**: Full browser automation capabilities
- 🎥 **Recording**: Optional session recording
- 🔐 **Authentication**: API key based access
- 💰 **Billing**: Per-second compute time billing
- 📊 **Analytics**: Request logging to Firebase

## API Endpoints

### POST /execute
Execute custom Playwright scripts with optional recording.

**Request:**
```json
{
  "script": "page.goto('https://example.com'); result['title'] = page.title()",
  "record_session": true,
  "api_key": "your-api-key"
}
```

**Response:**
```json
{
  "status": "success",
  "result": {...},
  "recording": {
    "available": true,
    "format": "webm",
    "size_bytes": 1234567,
    "video_base64": "..."
  },
  "billing_info": {
    "compute_time_seconds": 2.345,
    "cost_usd": 0.002345,
    "user_id": "user123"
  }
}
```

### Other Endpoints
- `POST /scrape` - Web scraping automation
- `POST /form` - Form automation
- `POST /search` - Search automation

## Billing

- **Rate**: $0.001 per second of compute time
- **Tracking**: All requests logged to Firebase
- **User Management**: API keys linked to user accounts

## Deployment

```bash
modal deploy playwright_automation.py
```

## Environment Setup

1. Set up Firebase project credentials
2. Configure Modal secrets for Firebase access
3. Deploy to Modal

## Security

- Input validation and sanitization
- Dangerous code keyword blocking  
- API key authentication
- Request logging and monitoring