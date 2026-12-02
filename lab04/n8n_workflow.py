{
  "name": "Lab 4: NetLink complaint workflow",
  "nodes": [
    {
      "parameters": {},
      "type": "n8n-nodes-base.manualTrigger",
      "typeVersion": 1,
      "position": [
        0,
        300
      ],
      "id": "manual-trigger",
      "name": "When clicking Test workflow"
    },
    {
      "parameters": {
        "assignments": {
          "assignments": [
            {
              "id": "a1",
              "name": "complaint",
              "type": "string",
              "value": "I was charged GHS 350 this month instead of my usual GHS 250 for the 50 Mbps plan. Nobody told me about any price change. Please explain and refund the difference."
            }
          ]
        },
        "options": {}
      },
      "type": "n8n-nodes-base.set",
      "typeVersion": 3.4,
      "position": [
        220,
        300
      ],
      "id": "complaint",
      "name": "Complaint"
    },
    {
      "parameters": {
        "promptType": "define",
        "text": "Rate the customer's mood. Reply with ONE word: calm, frustrated or angry.\n\n{{ $('Complaint').item.json.complaint }}",
        "hasOutputParser": false
      },
      "type": "@n8n/n8n-nodes-langchain.chainLlm",
      "typeVersion": 1.5,
      "position": [
        460,
        180
      ],
      "id": "sentiment",
      "name": "Sentiment"
    },
    {
      "parameters": {
        "inputText": "={{ $('Complaint').item.json.complaint }}",
        "categories": {
          "categories": [
            {
              "category": "billing",
              "description": "Charges, price changes, refunds, double payments, invoices"
            },
            {
              "category": "network",
              "description": "Slow internet, outages, disconnections, faults"
            },
            {
              "category": "account",
              "description": "Address transfer, phone number, name or account detail changes"
            }
          ]
        },
        "options": {
          "fallback": "other",
          "multiClass": false
        }
      },
      "type": "@n8n/n8n-nodes-langchain.textClassifier",
      "typeVersion": 1,
      "position": [
        460,
        420
      ],
      "id": "router",
      "name": "Route by Category"
    },
    {
      "parameters": {
        "promptType": "define",
        "text": "Complaint: {{ $('Complaint').item.json.complaint }}",
        "hasOutputParser": false,
        "messages": {
          "messageValues": [
            {
              "message": "You write replies for NetLink Ghana Customer Care (fictional). Follow the complaint-reply skill: plain text, 90 to 150 words, English. Open with one sentence showing you understood. Answer EVERY issue. Never promise a refund, credit or repair time that the policy below does not allow; say it 'will be reviewed'. Never ask for passwords, PINs or card numbers. End with 'Kind regards, NetLink Ghana Customer Care' and a line 'Ref: NL-<CATEGORY>-<4 digits>'. Customer mood: {{ $('Sentiment').item.json.text }}. BILLING POLICY: price changes need 30 days notice; billing reviews are answered within 3 working days; confirmed errors are credited to the next bill within 7 working days; never ask for payment details, only the account number (NL-123456)."
            }
          ]
        }
      },
      "type": "@n8n/n8n-nodes-langchain.chainLlm",
      "typeVersion": 1.5,
      "position": [
        760,
        140
      ],
      "id": "billing-writer",
      "name": "Billing Writer"
    },
    {
      "parameters": {
        "promptType": "define",
        "text": "Complaint: {{ $('Complaint').item.json.complaint }}",
        "hasOutputParser": false,
        "messages": {
          "messageValues": [
            {
              "message": "You write replies for NetLink Ghana Customer Care (fictional). Follow the complaint-reply skill: plain text, 90 to 150 words, English. Open with one sentence showing you understood. Answer EVERY issue. Never promise a refund, credit or repair time that the policy below does not allow; say it 'will be reviewed'. Never ask for passwords, PINs or card numbers. End with 'Kind regards, NetLink Ghana Customer Care' and a line 'Ref: NL-<CATEGORY>-<4 digits>'. Customer mood: {{ $('Sentiment').item.json.text }}. NETWORK POLICY: faults are ticketed and a technician calls within 24 hours; area faults have no fixed repair time and get an update every 24 hours; credit only after a confirmed outage, never promised in advance; do not state a cause."
            }
          ]
        }
      },
      "type": "@n8n/n8n-nodes-langchain.chainLlm",
      "typeVersion": 1.5,
      "position": [
        760,
        320
      ],
      "id": "network-writer",
      "name": "Network Writer"
    },
    {
      "parameters": {
        "promptType": "define",
        "text": "Complaint: {{ $('Complaint').item.json.complaint }}",
        "hasOutputParser": false,
        "messages": {
          "messageValues": [
            {
              "message": "You write replies for NetLink Ghana Customer Care (fictional). Follow the complaint-reply skill: plain text, 90 to 150 words, English. Open with one sentence showing you understood. Answer EVERY issue. Never promise a refund, credit or repair time that the policy below does not allow; say it 'will be reviewed'. Never ask for passwords, PINs or card numbers. End with 'Kind regards, NetLink Ghana Customer Care' and a line 'Ref: NL-<CATEGORY>-<4 digits>'. Customer mood: {{ $('Sentiment').item.json.text }}. ACCOUNT POLICY: transfers need a site check (1 to 3 working days) and a GHS 50 fee; coverage is confirmed only after the check; a phone number change needs verification (SMS or a shop visit with Ghana Card); requests answered within 2 working days."
            }
          ]
        }
      },
      "type": "@n8n/n8n-nodes-langchain.chainLlm",
      "typeVersion": 1.5,
      "position": [
        760,
        500
      ],
      "id": "account-writer",
      "name": "Account Writer"
    },
    {
      "parameters": {
        "assignments": {
          "assignments": [
            {
              "id": "e1",
              "name": "reply",
              "type": "string",
              "value": "=ESCALATE to a human agent. Not billing, network or account.\nComplaint: {{ $('Complaint').item.json.complaint }}"
            }
          ]
        },
        "options": {}
      },
      "type": "n8n-nodes-base.set",
      "typeVersion": 3.4,
      "position": [
        760,
        680
      ],
      "id": "escalate",
      "name": "Escalate to Human"
    },
    {
      "parameters": {
        "promptType": "define",
        "text": "Review this customer care reply. Check: every issue answered; no refund, credit or repair time promised unless allowed; polite; clear next step with a timeframe; 90 to 150 words; has a Ref line. Reply with exactly 'PASS' if all are met, otherwise 'REVISE: <what to fix>'.\n\nComplaint: {{ $('Complaint').item.json.complaint }}\n\nReply:\n{{ $json.text }}",
        "hasOutputParser": false
      },
      "type": "@n8n/n8n-nodes-langchain.chainLlm",
      "typeVersion": 1.5,
      "position": [
        1060,
        320
      ],
      "id": "evaluator",
      "name": "Evaluator"
    },
    {
      "parameters": {
        "conditions": {
          "options": {
            "caseSensitive": true,
            "leftValue": "",
            "typeValidation": "strict",
            "version": 2
          },
          "conditions": [
            {
              "id": "c1",
              "leftValue": "={{ $json.text }}",
              "rightValue": "PASS",
              "operator": {
                "type": "string",
                "operation": "startsWith"
              }
            }
          ],
          "combinator": "and"
        },
        "options": {}
      },
      "type": "n8n-nodes-base.if",
      "typeVersion": 2.2,
      "position": [
        1340,
        320
      ],
      "id": "passed",
      "name": "Passed?"
    },
    {
      "parameters": {
        "promptType": "define",
        "text": "Rewrite the reply below and fix ONLY the problems listed. Keep plain text, 90 to 150 words, and the Ref line.\n\nReply:\n{{ $('Billing Writer').isExecuted ? $('Billing Writer').item.json.text : ($('Network Writer').isExecuted ? $('Network Writer').item.json.text : $('Account Writer').item.json.text) }}\n\nProblems:\n{{ $('Evaluator').item.json.text }}",
        "hasOutputParser": false
      },
      "type": "@n8n/n8n-nodes-langchain.chainLlm",
      "typeVersion": 1.5,
      "position": [
        1620,
        460
      ],
      "id": "revise-draft",
      "name": "Revise Draft"
    },
    {
      "parameters": {
        "assignments": {
          "assignments": [
            {
              "id": "f1",
              "name": "reply",
              "type": "string",
              "value": "={{ $json.text }}"
            }
          ]
        },
        "options": {}
      },
      "type": "n8n-nodes-base.set",
      "typeVersion": 3.4,
      "position": [
        1900,
        300
      ],
      "id": "final",
      "name": "Final Reply"
    },
    {
      "parameters": {
        "model": "openai/gpt-oss-20b",
        "options": {
          "temperature": 0.3
        }
      },
      "type": "@n8n/n8n-nodes-langchain.lmChatGroq",
      "typeVersion": 1,
      "position": [
        460,
        340
      ],
      "id": "groq-for-sentiment",
      "name": "Groq for Sentiment",
      "credentials": {
        "groqApi": {
          "id": "REPLACE_IN_N8N",
          "name": "Groq account"
        }
      }
    },
    {
      "parameters": {
        "model": "openai/gpt-oss-20b",
        "options": {
          "temperature": 0.3
        }
      },
      "type": "@n8n/n8n-nodes-langchain.lmChatGroq",
      "typeVersion": 1,
      "position": [
        760,
        300
      ],
      "id": "groq-for-billing-writer",
      "name": "Groq for Billing Writer",
      "credentials": {
        "groqApi": {
          "id": "REPLACE_IN_N8N",
          "name": "Groq account"
        }
      }
    },
    {
      "parameters": {
        "model": "openai/gpt-oss-20b",
        "options": {
          "temperature": 0.3
        }
      },
      "type": "@n8n/n8n-nodes-langchain.lmChatGroq",
      "typeVersion": 1,
      "position": [
        760,
        480
      ],
      "id": "groq-for-network-writer",
      "name": "Groq for Network Writer",
      "credentials": {
        "groqApi": {
          "id": "REPLACE_IN_N8N",
          "name": "Groq account"
        }
      }
    },
    {
      "parameters": {
        "model": "openai/gpt-oss-20b",
        "options": {
          "temperature": 0.3
        }
      },
      "type": "@n8n/n8n-nodes-langchain.lmChatGroq",
      "typeVersion": 1,
      "position": [
        760,
        660
      ],
      "id": "groq-for-account-writer",
      "name": "Groq for Account Writer",
      "credentials": {
        "groqApi": {
          "id": "REPLACE_IN_N8N",
          "name": "Groq account"
        }
      }
    },
    {
      "parameters": {
        "model": "openai/gpt-oss-20b",
        "options": {
          "temperature": 0.3
        }
      },
      "type": "@n8n/n8n-nodes-langchain.lmChatGroq",
      "typeVersion": 1,
      "position": [
        1060,
        480
      ],
      "id": "groq-for-evaluator",
      "name": "Groq for Evaluator",
      "credentials": {
        "groqApi": {
          "id": "REPLACE_IN_N8N",
          "name": "Groq account"
        }
      }
    },
    {
      "parameters": {
        "model": "openai/gpt-oss-20b",
        "options": {
          "temperature": 0.3
        }
      },
      "type": "@n8n/n8n-nodes-langchain.lmChatGroq",
      "typeVersion": 1,
      "position": [
        1620,
        620
      ],
      "id": "groq-for-revise-draft",
      "name": "Groq for Revise Draft",
      "credentials": {
        "groqApi": {
          "id": "REPLACE_IN_N8N",
          "name": "Groq account"
        }
      }
    },
    {
      "parameters": {
        "model": "openai/gpt-oss-20b",
        "options": {
          "temperature": 0.3
        }
      },
      "type": "@n8n/n8n-nodes-langchain.lmChatGroq",
      "typeVersion": 1,
      "position": [
        460,
        600
      ],
      "id": "groq-for-router",
      "name": "Groq for Router",
      "credentials": {
        "groqApi": {
          "id": "REPLACE_IN_N8N",
          "name": "Groq account"
        }
      }
    }
  ],
  "connections": {
    "When clicking Test workflow": {
      "main": [
        [
          {
            "node": "Complaint",
            "type": "main",
            "index": 0
          }
        ]
      ]
    },
    "Complaint": {
      "main": [
        [
          {
            "node": "Sentiment",
            "type": "main",
            "index": 0
          },
          {
            "node": "Route by Category",
            "type": "main",
            "index": 0
          }
        ]
      ]
    },
    "Route by Category": {
      "main": [
        [
          {
            "node": "Billing Writer",
            "type": "main",
            "index": 0
          }
        ],
        [
          {
            "node": "Network Writer",
            "type": "main",
            "index": 0
          }
        ],
        [
          {
            "node": "Account Writer",
            "type": "main",
            "index": 0
          }
        ],
        [
          {
            "node": "Escalate to Human",
            "type": "main",
            "index": 0
          }
        ]
      ]
    },
    "Billing Writer": {
      "main": [
        [
          {
            "node": "Evaluator",
            "type": "main",
            "index": 0
          }
        ]
      ]
    },
    "Network Writer": {
      "main": [
        [
          {
            "node": "Evaluator",
            "type": "main",
            "index": 0
          }
        ]
      ]
    },
    "Account Writer": {
      "main": [
        [
          {
            "node": "Evaluator",
            "type": "main",
            "index": 0
          }
        ]
      ]
    },
    "Evaluator": {
      "main": [
        [
          {
            "node": "Passed?",
            "type": "main",
            "index": 0
          }
        ]
      ]
    },
    "Passed?": {
      "main": [
        [
          {
            "node": "Final Reply",
            "type": "main",
            "index": 0
          }
        ],
        [
          {
            "node": "Revise Draft",
            "type": "main",
            "index": 0
          }
        ]
      ]
    },
    "Revise Draft": {
      "main": [
        [
          {
            "node": "Final Reply",
            "type": "main",
            "index": 0
          }
        ]
      ]
    },
    "Groq for Sentiment": {
      "ai_languageModel": [
        [
          {
            "node": "Sentiment",
            "type": "ai_languageModel",
            "index": 0
          }
        ]
      ]
    },
    "Groq for Billing Writer": {
      "ai_languageModel": [
        [
          {
            "node": "Billing Writer",
            "type": "ai_languageModel",
            "index": 0
          }
        ]
      ]
    },
    "Groq for Network Writer": {
      "ai_languageModel": [
        [
          {
            "node": "Network Writer",
            "type": "ai_languageModel",
            "index": 0
          }
        ]
      ]
    },
    "Groq for Account Writer": {
      "ai_languageModel": [
        [
          {
            "node": "Account Writer",
            "type": "ai_languageModel",
            "index": 0
          }
        ]
      ]
    },
    "Groq for Evaluator": {
      "ai_languageModel": [
        [
          {
            "node": "Evaluator",
            "type": "ai_languageModel",
            "index": 0
          }
        ]
      ]
    },
    "Groq for Revise Draft": {
      "ai_languageModel": [
        [
          {
            "node": "Revise Draft",
            "type": "ai_languageModel",
            "index": 0
          }
        ]
      ]
    },
    "Groq for Router": {
      "ai_languageModel": [
        [
          {
            "node": "Route by Category",
            "type": "ai_languageModel",
            "index": 0
          }
        ]
      ]
    }
  },
  "active": false,
  "settings": {
    "executionOrder": "v1"
  },
  "pinData": {},
  "meta": {
    "templateCredsSetupCompleted": false
  },
  "tags": []
}