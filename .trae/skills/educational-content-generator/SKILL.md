---
name: "educational-content-generator"
description: "Converts uploaded documents (PDF, Word, TXT) into structured educational resources including PPT outlines and video scripts using Qwen3.6-35B-A3B-AWQ model. Invoke when users need to transform documents into teaching materials."
---

# Educational Content Generator

## Overview

This skill transforms uploaded documents into structured educational resources by leveraging the Qwen3.6-35B-A3B-AWQ large language model. It analyzes document content and generates:

- Detailed document analysis reports
- Professional PPT outlines with content suggestions
- Teaching video scripts with timeline and visual descriptions

## Features

- **Document Analysis**: Deep understanding of document structure and core content
- **PPT Generation**: Creates well-structured presentation outlines with visual recommendations
- **Video Script Creation**: Generates engaging 3-5 minute teaching video scripts
- **Multi-format Support**: Handles PDF, Word (.docx), and TXT files
- **OpenAI API Integration**: Uses Qwen3.6-35B-A3B-AWQ model via OpenAI compatible API

## How It Works

1. **Document Upload**: User uploads a PDF, Word, or TXT file
2. **Content Analysis**: The system parses and analyzes the document content
3. **LLM Processing**: Qwen3.6-35B-A3B-AWQ model processes the content to:
   - Generate document analysis report
   - Create PPT outline with content and visual suggestions
   - Develop teaching video script with timeline
4. **Results Display**: User receives structured educational resources

## Project Structure

```
Educational-Content-Generator/
├── app/
│   ├── main.py                 # Flask application entry point
│   ├── routes/                 # API routes
│   ├── services/               # Core functionality
│   │   ├── llm_service.py      # LLM API integration
│   │   ├── content_generator.py # Content generation logic
│   │   └── prompt_templates.py  # LLM prompt templates
│   └── utils/                  # Utility functions
│       └── document_parser.py   # Document parsing utilities
├── templates/                  # Frontend templates
│   └── index.html              # Main web interface
├── config.py                   # Configuration settings
└── requirements.txt            # Python dependencies
```

## API Configuration

The skill connects to the Qwen3.6-35B-A3B-AWQ model via OpenAI compatible API:

- **API URL**: `http://10.1.88.112:8000/v1`
- **API Key**: `123456`
- **Model**: `Qwen3.6-35B-A3B-AWQ`

## Usage Instructions

### Starting the Service

```powershell
cd Educational-Content-Generator
$env:PYTHONPATH="."
python -m app.main
```

The service will run at `http://127.0.0.1:5000`

### Uploading Documents

1. Open the web interface in your browser
2. Click or drag files to the upload area
3. Supported formats: PDF, Word (.docx), TXT
4. Click "Start Generating Educational Resources"
5. Wait for the system to process and generate content

### Output Format

The system generates three main components:

1. **Document Analysis Report**
   - Document topic and target audience
   - Core knowledge points
   - Document structure analysis
   - Educational value assessment

2. **PPT Generation Plan**
   - PPT title and structure
   - Cover page, table of contents
   - Content pages with key points
   - Visual recommendations
   - Summary and conclusion pages

3. **Video Script Plan**
   - Video title and style
   - Timeline with time markers
   - Script with narration and visuals
   - Opening and closing segments

## Technical Requirements

- Python 3.10+
- Flask 3.0.0
- PyPDF2 3.0.1 (PDF parsing)
- python-docx 1.1.0 (Word parsing)
- requests 2.31.0 (API communication)

## Example Use Cases

### Academic Content
- Convert research papers into lecture materials
- Transform textbooks into presentation slides
- Create teaching videos from course notes

### Corporate Training
- Generate training materials from policy documents
- Create onboarding videos from employee handbooks
- Develop presentation slides from technical manuals

### K-12 Education
- Transform curriculum materials into engaging presentations
- Create educational videos from lesson plans
- Generate visual aids from textbook content

## Troubleshooting

### Common Issues

1. **File Upload Errors**
   - Ensure files have valid extensions (.pdf, .docx, .txt)
   - Check file size (max 50MB)
   - Verify file format compatibility

2. **API Connection Issues**
   - Ensure the Qwen3.6 API is accessible at `http://10.1.88.112:8000/v1`
   - Verify API key is correct
   - Check network connectivity

3. **Processing Time**
   - Large documents may take longer to process
   - Complex content may require additional processing time
   - Be patient during the generation process

## Customization

To customize the skill:

1. **Modify Prompt Templates**: Edit `app/services/prompt_templates.py` to adjust LLM prompts
2. **Change API Configuration**: Update `config.py` with different API settings
3. **Adjust Output Format**: Modify the frontend templates and parsing logic
4. **Extend File Support**: Add additional document format parsers

## Deployment

For production deployment:

1. Use a WSGI server like Gunicorn or uWSGI
2. Set up proper error handling and logging
3. Configure appropriate resource limits
4. Implement authentication if required
5. Set up secure file handling

## Support

If you encounter issues:

1. Check server logs for error messages
2. Verify API connectivity
3. Ensure document format compatibility
4. Contact system administrator for technical support