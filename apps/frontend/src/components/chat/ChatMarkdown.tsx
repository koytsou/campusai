"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

type Props = {
  content: string;
  className?: string;
};

export default function ChatMarkdown({ content, className = "" }: Props) {
  return (
    <div className={`chat-markdown ${className}`}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          p: ({ children }) => <p className="chat-md-p">{children}</p>,
          ul: ({ children }) => <ul className="chat-md-ul">{children}</ul>,
          ol: ({ children }) => <ol className="chat-md-ol">{children}</ol>,
          li: ({ children }) => <li className="chat-md-li">{children}</li>,
          strong: ({ children }) => <strong className="chat-md-strong">{children}</strong>,
          em: ({ children }) => <em className="chat-md-em">{children}</em>,
          h1: ({ children }) => <h1 className="chat-md-h1">{children}</h1>,
          h2: ({ children }) => <h2 className="chat-md-h2">{children}</h2>,
          h3: ({ children }) => <h3 className="chat-md-h3">{children}</h3>,
          code: ({ children }) => <code className="chat-md-code">{children}</code>,
          pre: ({ children }) => <pre className="chat-md-pre">{children}</pre>,
          blockquote: ({ children }) => (
            <blockquote className="chat-md-blockquote">{children}</blockquote>
          ),
          table: ({ children }) => (
            <div className="chat-md-table-wrap">
              <table className="chat-md-table">{children}</table>
            </div>
          ),
          thead: ({ children }) => <thead className="chat-md-thead">{children}</thead>,
          tbody: ({ children }) => <tbody className="chat-md-tbody">{children}</tbody>,
          tr: ({ children }) => <tr className="chat-md-tr">{children}</tr>,
          th: ({ children }) => <th className="chat-md-th">{children}</th>,
          td: ({ children }) => <td className="chat-md-td">{children}</td>,
          hr: () => <hr className="chat-md-hr" />,
          a: ({ href, children }) => (
            <a className="chat-md-a" href={href} target="_blank" rel="noopener noreferrer">
              {children}
            </a>
          ),
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}