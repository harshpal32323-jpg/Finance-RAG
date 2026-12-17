
from http import client
import os
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI 
from langchain_huggingface import HuggingFaceEmbeddings
from google import genai 

load_dotenv()

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
llm = ChatGoogleGenerativeAI(model= "gemini-3.8-flash")

for m in client.models.list():
    print(m.name, "_", m.display_name)
