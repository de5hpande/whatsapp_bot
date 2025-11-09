from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_google_vertexai import ChatVertexAI
from src.auth.gcloud_auth import setup_gcloud_auth
from src.utils.config_loader import load_config
from dotenv import load_dotenv
load_dotenv()
import os


class LLMLoader:
    def __init__(self):
        setup_gcloud_auth()
        self.config = load_config()
        self.api_key_ChatOpenAI=os.getenv("API_KEY_CHATOPENAI")
        self.api_key_ChatGoogleGenerativeAI=os.getenv("GOOGLE_API_KEY")
        self.api_key_ChatVertexAI=os.getenv("GOOGLE_API_KEY")

    def load_llm(self):
        llm=self.config["llm"]
        provider_key = llm["google"]["provider"]
        llm_config = llm["google"]
        model_name = llm_config.get("model_name")
        temperature = llm_config.get("temperature", 0.2)

        if provider_key == "ChatOpenAI":
            llm=ChatOpenAI(model=model_name, temperature=temperature,api_key=self.api_key_ChatOpenAI)
            return llm
        elif provider_key == "google":
            llm=ChatGoogleGenerativeAI(model=model_name, temperature=temperature,api_key=self.api_key_ChatGoogleGenerativeAI)
            return llm
        elif provider_key == "vertex":
            llm=ChatVertexAI(model=model_name, temperature=temperature)
            return llm
        else:
            raise ValueError(f"Invalid provider: {provider_key}")


if __name__ == "__main__":
    llm_loader=LLMLoader()
    llm=llm_loader.load_llm()
    result=llm.invoke("tell me about the history of python")
    print(result)