import { useState, useEffect, useRef } from "react";
import axios from "axios";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import ChatInput from "../ChatInput/ChatInput";
import { FaHome, FaRegBuilding, FaKey } from "react-icons/fa";
import styles from "./Home.module.scss";

const Home = () => {
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  // const handleSendMessage = async (userInput) => {
  //   const newMessages = [...messages, { role: "user", content: userInput }];
  //   setMessages(newMessages);
  //   setIsLoading(true);

  //   try {
  //     const response = await axios.post(
  //       "http://localhost:3001/api/agent-search",
  //       {
  //         messages: newMessages.map(({ role, content }) => ({ role, content })),
  //       }
  //     );

  //     const aiMessage = { role: "assistant", content: response.data.reply };
  //     setMessages((prevMessages) => [...prevMessages, aiMessage]);
  //   } catch (error) {
  //     console.error("Error fetching AI response:", error);
  //     const errorMessage = {
  //       role: "assistant",
  //       content: "Sorry, I ran into an error. Please try again.",
  //     };
  //     setMessages((prevMessages) => [...prevMessages, errorMessage]);
  //   } finally {
  //     setIsLoading(false);
  //   }
  // };

  // A helper function to format the agent's complex response into a readable string
  const formatAgentResponse = (data) => {
    if (!data || !data.summary_text) {
      return "I couldn't get a valid response from the agents.";
    }

    let formattedString = data.summary_text + "\n\n";

    if (data.properties && data.properties.length > 0) {
      data.properties.forEach((prop, index) => {
        const price = prop.price
          ? `₹${prop.price.toLocaleString("en-IN")}`
          : "N/A";
        formattedString += `${index + 1}. **[${prop.original_title}](${
          prop.source_url
        })**\n`;
        formattedString += `   - **Price:** ${price}\n`;
        formattedString += `   - **Location:** ${
          prop.location_details || "N/A"
        }\n`;
        formattedString += `   - **Summary:** ${prop.summary}\n\n`;
      });
    }

    return formattedString;
  };

  const handleSendMessage = async (userInput) => {
    // Add the user's message to the chat history immediately for a responsive UI
    const newMessages = [...messages, { role: "user", content: userInput }];
    setMessages(newMessages);
    setIsLoading(true);

    try {
      // --- CHANGE 1: The Request Body ---
      // We now send { query: userInput } to match the new backend.
      const response = await axios.post(
        "http://localhost:3001/api/agent-search",
        {
          query: userInput, // Send the single user input string as "query"
        }
      );

      // --- CHANGE 2: Handling the Response ---
      // The new backend sends a structured object, not a simple 'reply'.
      // We use our helper function to format it for display.
      const formattedReply = formatAgentResponse(response.data);

      const aiMessage = { role: "assistant", content: formattedReply };

      // Use the functional form of setState to ensure you're updating based on the latest state
      setMessages((prevMessages) => [...prevMessages, aiMessage]);
    } catch (error) {
      console.error("Error fetching AI response:", error);
      const errorMessage = {
        role: "assistant",
        content:
          "Sorry, I ran into an error. Please check the console and try again.",
      };
      setMessages((prevMessages) => [...prevMessages, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <main className={styles.home}>
      {messages.length === 0 ? (
        <div className={styles.welcomeScreen}>
          <div className={styles.iconRow}>
            <FaHome size={32} />
            <FaRegBuilding size={32} />
            <FaKey size={32} />
          </div>
          <h1>Find the best property for you</h1>
          <p>
            Tell me what you're looking for, and I'll find the perfect match.
          </p>
        </div>
      ) : (
        <div className={styles.chatWindow}>
          {messages.map((msg, index) => (
            <div
              key={index}
              className={`${styles.message} ${styles[msg.role]}`}
            >
              <div className={styles.messageContent}>
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {msg.content}
                </ReactMarkdown>
              </div>
            </div>
          ))}
          {isLoading && (
            <div className={`${styles.message} ${styles.assistant}`}>
              <div className={styles.typingIndicator}>
                <span></span>
                <span></span>
                <span></span>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>
      )}
      <ChatInput onSendMessage={handleSendMessage} isLoading={isLoading} />
    </main>
  );
};

export default Home;
