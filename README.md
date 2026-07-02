# 📰 AI News Summarizer & Sentiment Analyzer

A Flask-based web application that fetches **live news articles** from **Google News RSS**, generates concise summaries, performs **sentiment analysis**, detects **news source bias**, and extracts **named entities** using Natural Language Processing (NLP).

Unlike many news applications, this project **does not require a paid News API key**, as it retrieves real-time news directly from Google News RSS feeds.

---

## 📌 Features

* 🌍 Fetches live news from Google News RSS
* 📰 Browse news by category and country
* ✂️ Adjustable summary length (Short, Medium, Long)
* 😊 Sentiment Analysis using VADER NLP
* ⚖️ Source Bias Detection (Left, Center, Right)
* 🧠 Named Entity Recognition using spaCy
* 📱 Responsive web interface
* ⚡ Fast loading with lightweight Flask backend
* 🔑 No API key required

---

## 🛠️ Tech Stack

### Frontend

* HTML5
* CSS3
* JavaScript

### Backend

* Python
* Flask

### NLP & AI

* VADER Sentiment Analysis
* spaCy (Named Entity Recognition)

### Data Source

* Google News RSS Feed

### Libraries

* Flask
* Requests
* VADER Sentiment
* spaCy
* XML ElementTree
* Regular Expressions (re)

---

## 📂 Project Structure

```text
AI-News-Summarizer/
│
├── app.py
├── requirements.txt
├── templates/
│   └── index.html
├── static/
│   ├── css/
│   ├── js/
│   └── images/
└── README.md
```

---

## ⚙️ Installation

### 1. Clone the repository

```bash
git clone https://github.com/yourusername/AI-News-Summarizer.git
cd AI-News-Summarizer
```

### 2. Create a virtual environment

Windows

```bash
python -m venv venv
venv\Scripts\activate
```

Linux / macOS

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Install spaCy English model

```bash
python -m spacy download en_core_web_sm
```

### 5. Run the application

```bash
python app.py
```

Open your browser and visit

```text
http://127.0.0.1:5000
```

---

## 🚀 How It Works

1. User selects a news category and country.
2. Flask sends a request to the Google News RSS feed.
3. RSS XML data is parsed into news articles.
4. Headlines are cleaned and summarized.
5. VADER analyzes the sentiment of each headline.
6. Source names are checked against a curated bias mapping.
7. spaCy extracts people, organizations, and locations mentioned in the news.
8. Results are displayed in a clean and interactive interface.

---

## 🧠 NLP Features

### Sentiment Analysis

The application uses the **VADER Sentiment Analyzer** to classify news headlines into:

* Positive
* Neutral
* Negative

It also returns a sentiment polarity score.

---

### Named Entity Recognition

spaCy identifies important entities such as:

* People
* Organizations
* Locations

Example:

Headline:

> Apple announces new AI features in California

Entities Extracted:

* Person: —
* Organization: Apple
* Location: California

---

### Source Bias Detection

The application classifies news sources using a predefined mapping based on publicly available media-bias references.

Possible labels include:

* Left-Leaning
* Left-Center
* Center
* Right-Leaning

---

## 🌎 Supported News Categories

* General
* Business
* Technology
* Sports
* Science
* Health
* Entertainment

---

## 🌍 Supported Countries

The application supports multiple regions including:

* India
* United States
* United Kingdom
* Canada
* Australia
* Germany
* France
* Japan
* Brazil
* Singapore
* UAE
* China
* South Korea
* Italy
* Spain
* Mexico
* Russia
* South Africa
* Nigeria
* Egypt

---

## 📚 Concepts Used

* Flask Routing
* REST API Design
* XML Parsing
* RSS Feeds
* Natural Language Processing
* Sentiment Analysis
* Named Entity Recognition
* Regular Expressions
* JSON Responses
* HTTP Requests
* Modular Python Programming

---

## 🔮 Future Enhancements

* User authentication
* Save favorite articles
* AI-powered abstractive summarization using transformer models
* News search functionality
* Multilingual support
* News recommendation system
* Topic clustering
* Cloud deployment using Docker and AWS
* Database integration for article history

---

## 📸 Screenshots

Add screenshots of the application interface here.

---

## 👨‍💻 Author

**Kshitish Bhatt**

* GitHub: https://github.com/Kshitish8
* LinkedIn: https://linkedin.com/in/kshitish-bhatt-678836272

---

## 📄 License

This project is intended for educational and portfolio purposes.
