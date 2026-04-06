import multiprocessing
import uuid 

from config import config
from agent.agent import supervisor_agent
from vectoring import VectorStore


def Documnet_vectoring(pdf_path: str, collection_name: str):
    print(f"Processing document: {pdf_path}")
    vector_store = VectorStore(collection_name=collection_name)
    documents = vector_store.load_documents(pdf_path)
    
    chunks = vector_store.split_documents(documents)
    
    print("Indexing documents...")
    vector_store.index_documents(chunks, collection_name)


    


def main():
    print("Initializing LawAI...")

    document_data = [
        (config.CONSTITUTION_PDF_PATH, config.CONSTITUTION_COLLECTION_NAME),
        (config.ENGLISH_LAW_PDF_PATH, config.ENGLISH_COLLECTION_NAME),
        (config.MUSLIM_LAW_PDF_PATH, config.MUSLIM_COLLECTION_NAME),
        (config.THESAWALAMAI_LAW_PDF_PATH, config.THESAWALAME_COLLECTION_NAME),
        (config.CIVIL_LAW_PDF_PATH, config.CIVIL_COLLECTION_NAME),
        (config.KANDY_LAW_PDF_PATH, config.KANDY_COLLECTION_NAME),
        (config.ROMAN_LAW_PDF_PATH, config.ROMAN_COLLECTION_NAME),
        (config.PENAL_CODE_PDF_PATH, config.PENAL_CODE_COLLECTION_NAME),
        (config.CRIMINAL_LAW_PDF_PATH, config.CRIMINAL_COLLECTION_NAME),
    ]
    
    # Process documents in background (optional - can be commented out for testing)
    # for pdf_path, collection_name in document_data:
    #     multiprocessing.Process(target=Documnet_vectoring, args=(pdf_path, collection_name)).start()
    
    thread_id = uuid.uuid4()
    thread_config = {"configurable": {"thread_id": thread_id}}
    
    print("\n" + "="*50)
    print("LawAI - Sri Lankan Law Assistant")
    print("Covering: Constitution, Civil, Criminal, English, Penal Code,")
    print("Roman-Dutch, Kandyan, Thesawalamai, and Muslim Law")
    print("Type 'exit' or 'quit' to end the session.")
    print("Type 'reset' to start a new conversation.")
    print("="*50 + "\n")

    while True:
        try:
            query = input("\nYou: ").strip()
            
            if not query:
                continue
                
            if query.lower() in ["exit", "quit"]:
                print("\nGoodbye!")
                break
            
            if query.lower() == "reset":
                thread_id = uuid.uuid4()
                thread_config = {"configurable": {"thread_id": thread_id}}
                print("\n[Conversation reset. New session started.]")
                continue
                
            print("\nLawAI: ", end="", flush=True)
            
            messages = [{"role": "user", "content": query}]
            
            # Use stream_mode="updates" or "values" depending on what gives better incremental output
            # For a chat-like feel, we want to print the final response clearly.
            # If agent.stream yields events, we need to handle them.
            
            last_message_content = ""
            
            for event in supervisor_agent.stream(
                {"messages": messages}, 
                stream_mode="values", 
                config=thread_config
            ):
                # The 'values' mode returns the full state at each step.
                # We want to get the last message if it's from the assistant.
                current_messages = event.get("messages", [])
                if current_messages:
                    last_msg = current_messages[-1]
                    # Check if it's an AI message and different from what we've seen/printed
                    # Note: 'values' stream returns the WHOLE state, so we just wait for the final one or print incrementally if possible.
                    # A simpler approach for "values" is to just print the final result after the loop, 
                    # but to show activity we can print dots or just wait.
                    pass

            # After the loop, get the final state to print the response
            # Since we are inside the loop, 'event' holds the last state
            if 'event' in locals():
                final_messages = event.get("messages", [])
                if final_messages:
                    last_msg = final_messages[-1]
                    # Assuming the last message is the AI's response
                    if hasattr(last_msg, "content"):
                        print(last_msg.content)
                    else:
                        print(str(last_msg))
            
        except KeyboardInterrupt:
            print("\n\nExiting...")
            break
        except Exception as e:
            print(f"\nAn error occurred: {e}")

if __name__ == "__main__":
    main()
