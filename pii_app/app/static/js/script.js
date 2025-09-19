// Global variables
let currentFile = null;
let detectedPII = [];

// Tab functionality
function openTab(tabId) {
    // Hide all tab content
    const tabcontent = document.getElementsByClassName("tabcontent");
    for (let i = 0; i < tabcontent.length; i++) {
        tabcontent[i].classList.remove("active");
    }
    
    // Remove active class from all tab links
    const tablinks = document.getElementsByClassName("tablink");
    for (let i = 0; i < tablinks.length; i++) {
        tablinks[i].classList.remove("active");
    }
    
    // Show the specific tab content and set the button as active
    document.getElementById(tabId).classList.add("active");
    event.currentTarget.classList.add("active");
}

// Drag and drop functionality
function initializeDragAndDrop() {
    const uploadArea = document.getElementById('upload-area');
    
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.style.borderColor = '#1a56db';
        uploadArea.style.backgroundColor = '#f0f5ff';
    });
    
    uploadArea.addEventListener('dragleave', () => {
        uploadArea.style.borderColor = '#cbd5e0';
        uploadArea.style.backgroundColor = '';
    });
    
    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.style.borderColor = '#cbd5e0';
        uploadArea.style.backgroundColor = '';
        
        if (e.dataTransfer.files.length) {
            handleFiles(e.dataTransfer.files);
        }
    });
}

// Handle file selection
function handleFileSelect() {
    const fileInput = document.getElementById('file-input');
    handleFiles(fileInput.files);
}

function handleFiles(files) {
    if (files.length === 0) return;
    
    const file = files[0];
    currentFile = file;
    
    // Display file information
    const fileInfo = document.getElementById('file-info');
    fileInfo.innerHTML = `
        <strong>Selected file:</strong> ${file.name} <br>
        <strong>Type:</strong> ${file.type || 'Unknown'} <br>
        <strong>Size:</strong> ${formatFileSize(file.size)}
    `;
    fileInfo.classList.remove('hidden');
    
    // Show process button
    document.getElementById('process-file-btn').classList.remove('hidden');
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// Process text input
async function processText() {
    const textInput = document.getElementById('text-input');
    const text = textInput.value.trim();
    
    if (!text) {
        alert('Please enter some text to analyze.');
        return;
    }
    
    showLoading();
    
    try {
        const response = await fetch('/api/v1/process-text', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ text: text })
        });
        
        if (!response.ok) {
            throw new Error(`Server returned ${response.status}: ${response.statusText}`);
        }
        
        const result = await response.json();
        displayResults(result);
        
    } catch (error) {
        console.error('Error:', error);
        alert('An error occurred while processing the text. Please try again.');
    } finally {
        hideLoading();
    }
}

// Process file upload
async function processFile() {
    if (!currentFile) {
        alert('Please select a file first.');
        return;
    }
    
    showLoading();
    
    const formData = new FormData();
    formData.append('file', currentFile);
    
    try {
        const response = await fetch('/api/v1/process-file', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            throw new Error(`Server returned ${response.status}: ${response.statusText}`);
        }
        
        const result = await response.json();
        displayResults(result);
        
    } catch (error) {
        console.error('Error:', error);
        alert('An error occurred while processing the file. Please try again.');
    } finally {
        hideLoading();
    }
}

// Display results
function displayResults(result) {
    detectedPII = result.entities || [];
    
    const resultsDiv = document.getElementById('results');
    const alertBanner = document.getElementById('alert-banner');
    const alertMessage = document.getElementById('alert-message');
    const resultsContent = document.getElementById('results-content');
    const remediationOptions = document.getElementById('remediation-options');
    
    resultsDiv.classList.remove('hidden');
    
    // Scroll to results
    resultsDiv.scrollIntoView({ behavior: 'smooth' });
    
    // Show appropriate alert
    if (result.pii_detected) {
        // Find the highest confidence level
        const confidenceLevels = detectedPII.map(pii => pii.confidence);
        const highestConfidence = confidenceLevels.includes('High') ? 'High' : 
                                 confidenceLevels.includes('Medium') ? 'Medium' : 'Low';
        
        alertBanner.classList.remove('hidden');
        alertBanner.classList.add(highestConfidence.toLowerCase());
        
        const piiCount = detectedPII.length;
        alertMessage.textContent = `${piiCount} PII ${piiCount === 1 ? 'item' : 'items'} detected with ${highestConfidence} confidence`;
    } else {
        alertBanner.classList.remove('high', 'medium', 'low');
        alertBanner.classList.add('low');
        alertMessage.textContent = 'No PII detected';
        alertBanner.classList.remove('hidden');
    }
    
    // Display PII entities
    resultsContent.innerHTML = '';
    
    if (detectedPII.length > 0) {
        detectedPII.forEach((pii, index) => {
            const piiElement = document.createElement('div');
            piiElement.className = 'pii-entity';
            
            piiElement.innerHTML = `
                <div class="pii-entity-header">
                    <span class="pii-type">${pii.type}</span>
                    <span class="confidence ${pii.confidence.toLowerCase()}">${pii.confidence} confidence</span>
                </div>
                <div class="pii-text">${maskPII(pii.text, pii.type)}</div>
                ${pii.context ? `<div class="pii-context">Context: "${pii.context}"</div>` : ''}
                <div class="pii-location">Found in: ${pii.location}</div>
            `;
            
            resultsContent.appendChild(piiElement);
        });
        
        // Show remediation options
        remediationOptions.classList.remove('hidden');
    } else {
        resultsContent.innerHTML = '<p>No personally identifiable information was detected in the content.</p>';
        remediationOptions.classList.add('hidden');
    }
}

// Mask PII for display
function maskPII(text, type) {
    if (type === 'Aadhaar Number') {
        return text.replace(/\d{4}\s?\d{4}/, 'XXXX XXXX');
    } else if (type === 'PAN Number') {
        return text.replace(/[A-Z]{5}/, 'XXXXX');
    } else if (type === 'Driving License Number') {
        // Mask parts of DL number while keeping some characters for context
        return text.replace(/[A-Z0-9]/g, (char, index) => {
            return index < 4 || index > text.length - 5 ? char : 'X';
        });
    }
    return text; // Return as is if no specific masking rule
}

// Redact file
async function redactFile() {
    if (!currentFile || detectedPII.length === 0) {
        alert('No PII to redact or file not selected.');
        return;
    }
    
    showLoading();
    
    const formData = new FormData();
    formData.append('file', currentFile);
    formData.append('pii_entities_json', JSON.stringify(detectedPII));
    
    try {
        const response = await fetch('/api/v1/redact-file', {
            method: 'POST',
            body: formData
        }).then(debugResponse);
        
        if (!response.ok) {
            const errorText = await response.text();
            throw new Error(`Server error: ${response.status} - ${errorText}`);
        }
        
        // Get the filename from content-disposition header
        const contentDisposition = response.headers.get('content-disposition');
        let filename = `redacted_${currentFile.name}.txt`;
        
        if (contentDisposition) {
            const filenameMatch = contentDisposition.match(/filename="?(.+)"?/);
            if (filenameMatch && filenameMatch[1]) {
                filename = filenameMatch[1];
            }
        }
        
        // Get the content as blob
        const blob = await response.blob();
        
        // Create download link
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.style.display = 'none';
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        
        // Trigger download
        a.click();
        
        // Clean up
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);
        
        alert('Redacted file downloaded successfully.');
        
    } catch (error) {
        console.error('Redaction error:', error);
        showError(`Redaction failed: ${error.message}`);
    } finally {
        hideLoading();
    }
}
// Delete file
function deleteFile() {
    if (confirm('Are you sure you want to delete this file? This action cannot be undone.')) {
        currentFile = null;
        detectedPII = [];
        
        // Reset UI
        document.getElementById('file-info').classList.add('hidden');
        document.getElementById('process-file-btn').classList.add('hidden');
        document.getElementById('results').classList.add('hidden');
        document.getElementById('file-input').value = '';
        
        alert('File has been marked for deletion. No data has been stored on the server.');
    }
}

// Loading indicator
function showLoading() {
    const resultsContent = document.getElementById('results-content');
    resultsContent.innerHTML = '<div class="spinner"></div><p>Processing content for PII...</p>';
    document.getElementById('results').classList.remove('hidden');
    document.getElementById('remediation-options').classList.add('hidden');
}

function hideLoading() {
    // Loading is hidden when results are displayed
}

// Initialize the application when the page loads
document.addEventListener('DOMContentLoaded', function() {
    initializeDragAndDrop();
    
    // Set up event listeners
    document.getElementById('text-input').addEventListener('keydown', function(e) {
        if (e.ctrlKey && e.key === 'Enter') {
            processText();
        }
    });
});
function showError(message) {
    const alertBanner = document.getElementById('alert-banner');
    const alertMessage = document.getElementById('alert-message');
    
    alertBanner.classList.remove('hidden', 'high', 'medium', 'low');
    alertBanner.classList.add('high');
    alertMessage.textContent = message;
    alertBanner.classList.remove('hidden');
    
    // Scroll to error
    alertBanner.scrollIntoView({ behavior: 'smooth' });
}
function debugResponse(response) {
    console.log('Response status:', response.status);
    console.log('Response headers:');
    for (const [key, value] of response.headers.entries()) {
        console.log(`  ${key}: ${value}`);
    }
    return response;
}