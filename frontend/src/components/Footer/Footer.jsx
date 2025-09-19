import React from "react";
import styles from "./Footer.module.scss";

const Footer = () => {
  return (
    <footer className={styles.footer}>
      <a href="#">How it Works</a>
      <a href="#">About Us</a>
      <a href="#">Join the Team</a>
    </footer>
  );
};

export default Footer;
