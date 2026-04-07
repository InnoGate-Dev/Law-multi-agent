import multiprocessing
import uuid

from config import config
from core.logger import get_logger
from agent.agent import supervisor_agent
from vectoring import VectorStore

logger = get_logger(__name__)


def Documnet_vectoring(pdf_path: str, collection_name: str):
    logger.info("Processing document: %s → collection: %s", pdf_path, collection_name)
    vector_store = VectorStore(collection_name=collection_name)
    documents = vector_store.load_documents(pdf_path)
    chunks = vector_store.split_documents(documents)
    logger.info("Indexing %d chunk(s) into '%s'…", len(chunks), collection_name)
    vector_store.index_documents(chunks, collection_name)
    logger.info("Document vectoring complete for '%s'", pdf_path)


def main():
    logger.info("Initializing LawAI…")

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
                logger.info("User requested exit.")
                print("\nGoodbye!")
                break

            if query.lower() == "reset":
                thread_id = uuid.uuid4()
                thread_config = {"configurable": {"thread_id": thread_id}}
                logger.info("Conversation reset. New thread_id=%s", thread_id)
                print("\n[Conversation reset. New session started.]")
                continue

            logger.debug("User input: %s", query)

            print("\nLawAI: ", end="", flush=True)

            messages = [{"role": "user", "content": query}]

            last_message_content = ""

            for event in supervisor_agent.stream(
                {"messages": messages},
                stream_mode="values",
                config=thread_config
            ):
                current_messages = event.get("messages", [])
                if current_messages:
                    last_msg = current_messages[-1]
                    pass

            # After the loop, get the final state to print the response
            if 'event' in locals():
                final_messages = event.get("messages", [])
                if final_messages:
                    last_msg = final_messages[-1]
                    if hasattr(last_msg, "content"):
                        logger.debug("AI response (%d chars)", len(last_msg.content))
                        print(last_msg.content)
                    else:
                        logger.debug("AI response (non-content message)")
                        print(str(last_msg))

        except KeyboardInterrupt:
            logger.info("KeyboardInterrupt received — exiting.")
            print("\n\nExiting...")
            break
        except Exception as e:
            logger.error("An error occurred: %s", e, exc_info=True)
            print(f"\nAn error occurred: {e}")

if __name__ == "__main__":
    main()
