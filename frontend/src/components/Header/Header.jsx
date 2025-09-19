import { FaPaperPlane, FaChevronDown } from "react-icons/fa";
// import GroqLogo from "../assets/groq_logo.svg"; // You'll need to add a Groq logo SVG
import styles from "./Header.module.scss";

const Header = () => {
  return (
    <header className={styles.header}>
      <div className={styles.leftSection}>
        <div className={styles.logoWrapper}>
          <FaPaperPlane />
          <span>Property AI</span>
          <FaChevronDown />
        </div>
      </div>
      <div className={styles.centerSection}>
        <div className={styles.modelSelector}>
          <span>llama3-8b-8192</span>
          <FaChevronDown />
        </div>
      </div>
      <div className={styles.rightSection}>
        <button className={styles.loginButton}>Login</button>
      </div>
    </header>
  );
};

export default Header;
