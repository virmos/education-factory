# How the Internet & Computers Actually Work
## A Beginner-Friendly Guide for Educators & Curious Minds

> *"If you can't explain it to a six-year-old, you don't understand it yourself."* — Albert Einstein  
> 
> Welcome! If you are an educator, a teacher, or someone with zero background in computer science, this guide is written especially for you. You do not need to know any math, code, or technical jargon. We will explain how the digital world works using things you already know: **classrooms, phone calls, school libraries, postal mail, and lesson plans.**

---

## Table of Contents
1. [The Big Picture: Frontend vs. Backend](#1-the-big-picture-frontend-vs-backend)
2. [The Journey: What Happens When You Type a Website Name?](#2-the-journey-what-happens-when-you-type-a-website-name)
3. [The Internet's Phonebook: What is DNS?](#3-the-internets-phonebook-what-is-dns)
4. [TCP: The Polite Phone Call Rulebook](#4-tcp-the-polite-phone-call-rulebook)
5. [HTTP vs. HTTPS: The Postcard vs. The Sealed Safe](#5-http-vs-https-the-postcard-vs-the-sealed-safe)
6. [How Long Does a Connection Last?](#6-how-long-does-a-connection-last)
7. [Clicking from Page 1 to Page 2: Are We Redialing?](#7-clicking-from-page-1-to-page-2-are-we-redialing)
8. [What is a Web Server like Nginx? (The Master Receptionist)](#8-what-is-a-web-server-like-nginx-the-master-receptionist)
9. [How Does a Website Remember You? (The Visitor Badge & Cookies)](#9-how-does-a-website-remember-you-the-visitor-badge--cookies)
10. [What If You Never Log In? (Anonymous Visitors)](#10-what-if-you-never-log-in-anonymous-visitors)
11. [The Great Mystery: Stateful TCP Carrying Stateless HTTP](#11-the-great-mystery-stateful-tcp-carrying-stateless-http)
12. [Can Two Teachers in the Same School Share a Connection?](#12-can-two-teachers-in-the-same-school-share-a-connection)
13. [Why Do We Need HTTP If We Already Have TCP?](#13-why-do-we-need-http-if-we-already-have-tcp)
14. [How the Web Grew Up: HTTP/1 vs. HTTP/2 vs. HTTP/3](#14-how-the-web-grew-up-http1-vs-http2-vs-http3)
15. [The Teacher's Desk: Understanding TCP Flow Control (The Receive Window)](#15-the-teachers-desk-understanding-tcp-flow-control-the-receive-window)
16. [How Computers Multitask: The Event Loop](#16-how-computers-multitask-the-event-loop)
17. [Processes vs. Threads: Two Separate Classrooms vs. Two Teachers Sharing a Desk](#17-processes-vs-threads-two-separate-classrooms-vs-two-teachers-sharing-a-desk)
18. [A Tour of Computer Memory: What Does RAM Look Like?](#18-a-tour-of-computer-memory-what-does-ram-look-like)
19. [Bonus Everyday Questions](#19-bonus-everyday-questions)

---

## 1. The Big Picture: Frontend vs. Backend

### Q: What do programmers mean when they say "Frontend" and "Backend"?
**Answer:**  
Think of a school play:

* **The Frontend (The Stage):** This is everything the audience can see, touch, and hear. The actors, costumes, stage lighting, and curtains.  
  * *On your computer:* The Frontend is the website buttons, colors, text fonts, and animations that appear on your screen inside Google Chrome or Safari.
* **The Backend (Backstage & The Principal’s Office):** This is everything happening behind the curtain that makes the school function. The lighting technicians, the prop managers, the school records room with student files, and the principal making decisions.  
  * *On the internet:* The Backend is the distant, powerful computers (called **servers**) located in giant data warehouses that store your student grades, process credit card payments, and look up answers in databases.

---

## 2. The Journey: What Happens When You Type a Website Name?

### Q: When I type `www.wikipedia.org` and press Enter, what actually happens?
**Answer:**  
In less than half a second, an incredible relay race takes place:

```
[ Your Laptop ] ──1. What is the number for Wikipedia?──► [ DNS Phonebook ]
       │                                                          │
       │◄──2. Wikipedia's number is 208.80.154.224────────────────┘
       │
       ├──3. Hello! Are you there? (TCP Handshake)────────► [ Wikipedia Server ]
       │◄──4. Yes, I hear you! Let's talk securely────────┤
       │                                                  │
       ├──5. Please send me the article on History (HTTP)─►
       │◄──6. Here is the text and pictures!──────────────┘
```

1. Your computer asks: *"What is the physical address of Wikipedia?"*
2. An online directory called **DNS** translates that human name into a computer phone number (an **IP address**).
3. Your computer establishes a reliable connection with that computer (called **TCP**).
4. They perform a secret cryptographic handshake so nobody can spy on you (**HTTPS**).
5. Your computer asks for the webpage (**HTTP Request**).
6. The server sends the text and pictures back (**HTTP Response**), and your browser draws it on your screen.

---

## 3. The Internet's Phonebook: What is DNS?

### Q: What is an IP address, and why do we need DNS?
**Answer:**  
* **Computers don't understand names like "Google" or "School District."** They only understand numbers. Every single device connected to the internet has a unique numerical address called an **IP Address** (like `142.250.190.46`). It works exactly like a physical street address or a telephone number.
* **DNS (Domain Name System) is the giant Yellow Pages / Phonebook of the internet.**  
  Humans are great at remembering words (`amazon.com`), but terrible at remembering numbers (`205.251.242.103`).  
  When you type a website name, your computer calls the **DNS School Librarian** and asks: *"Which telephone number belongs to this school?"* The DNS server looks it up in its giant index and tells your browser: *"Dial this number."*

---

## 4. TCP: The Polite Phone Call Rulebook

### Q: What is TCP, and why can't computers just shout data at each other?
**Answer:**  
**TCP** (**T**ransmission **C**ontrol **P**rotocol) is the rulebook for having a polite, reliable conversation over a noisy wire.

Imagine you are reading a long list of student grades over a static-filled phone line. If you just shout the numbers without checking if the other person is listening, numbers will get lost.

TCP prevents this by doing two things:
1. **The 3-Way Handshake (The Polite Greeting):**  
   Before sending any real information, TCP insists on a 3-step check:
   * **Step 1 (SYN):** Your computer: *"Hello, can you hear me?"*
   * **Step 2 (SYN-ACK):** The server: *"Yes, I can hear you loud and clear! Can you hear me?"*
   * **Step 3 (ACK):** Your computer: *"Yes, I hear you too! Let's begin."*
   
2. **Delivery Guarantees (Certified Mail):**  
   Every piece of information is numbered like pages in a book (Page 1, Page 2, Page 3). If Page 2 gets lost in transit, the receiver stops and says: *"I received Page 1 and Page 3, but Page 2 is missing. Please resend Page 2!"* Nothing is ever lost or read out of order.

---

## 5. HTTP vs. HTTPS: The Postcard vs. The Sealed Safe

### Q: Why do web addresses start with `http://` or `https://`? What does the "S" mean?
**Answer:**  
The **"S" stands for Secure** (using encryption called TLS). 

Here is the difference:

* **HTTP (The Postcard):**  
  Sending data over standard HTTP is like mailing an **unsealed postcard**. Anyone who touches the postcard along the way—the mail carrier, the sorting office, or a neighbor looking over your shoulder—can read what is written on it. If you write your password on a postcard, everyone in the hallway can read it!
* **HTTPS (The Tamper-Proof Locked Safe):**  
  HTTPS takes that postcard, translates it into an unbreakable secret code, and locks it inside a titanium safe. Only your computer and the destination server hold the matching key. Even if a spy intercepts the package, all they see is scrambled gibberish.

### Q: How does my computer know the server isn't an imposter? (The ID Badge)
**Answer:**  
When your browser connects to your bank over HTTPS, the bank's server presents a **Digital Certificate**.  
Think of this as an **Official Government ID Badge** issued by a trusted authority (like a passport office or a school accreditation board). Your browser verifies the badge's holographic seal. If someone tries to create a fake copy of your bank's website, your browser warns you in bright red letters: *"DANGER: The security badge on this website is fake!"*

---

## 6. How Long Does a Connection Last?

### Q: Once a computer establishes a TCP connection, does it stay open forever?
**Answer:**  
* **In theory:** Yes! If you connect two computers with a cable, they could stay connected for 10 years without saying a single word.
* **In practice:** No. Computers close connections to save energy and memory.  
  Think of a parent calling the school front office. If the parent asks a question, gets an answer, and then goes completely silent for 60 seconds, the school receptionist politely hangs up the phone: *"Nobody is talking, so I need to free up this phone line for the next caller."*  
  Web servers typically wait **5 to 65 seconds** of silence before hanging up (this is called an **Idle Timeout**).

---

## 7. Clicking from Page 1 to Page 2: Are We Redialing?

### Q: If I am reading an article on Page 1 and click a link to Page 2, did I just make a brand-new connection?
**Answer:**  
**No! You stay on the same phone call.**

In the early days of the internet (1995), computers were clumsy: every single click hung up the phone and redialed. It made browsing agonizingly slow.

Today, computers use **Keep-Alive**:
* You call the school (establish the TCP connection).
* You ask: *"Please give me Page 1."* (The receptionist reads Page 1).
* You stay on the line!
* 5 seconds later, you say: *"Great, now please read me Page 2."*
* Because the phone call is already open, the server answers immediately without having to redial or do the 3-step greeting again!

*(Note: If you sit reading Page 1 for 10 minutes without clicking anything, the server will eventually hang up. When you finally click Page 2, your computer quietly dials again in the background).*

---

## 8. What is a Web Server like Nginx? (The Master Receptionist)

### Q: What is Nginx, and why do programmers talk about it so much?
**Answer:**  
Imagine a giant school district with **50,000 parents all calling the school at 8:00 AM on the first day of school.**

There are two ways the school can handle this:

* **The Old Way (Classic Servers like Apache):**  
  The school hires **50,000 separate receptionists**—one for every caller!  
  Each receptionist sits at their own desk. If a caller says, *"Hold on, let me find my pencil,"* that receptionist sits doing nothing, waiting for the caller. The school runs out of desks, chairs, and money. The entire office crashes under the weight.
* **The Nginx Way (The Super-Receptionist):**  
  Nginx hires just **4 master receptionists** (one for each computer processor core).  
  These receptionists **never sit waiting on hold**.  
  * Receptionist answers Phone 1: *"What do you need? A transcript? Got it, looking it up."* (Puts phone down).
  * Immediately answers Phone 2: *"Schedule? Here you go!"*
  * Immediately answers Phone 3: *"Lunch menu? Sending it now!"*
  * Phone 1's transcript is ready: Picks Phone 1 back up: *"Here is your transcript!"*

Because Nginx never sits idle, a single computer can juggle **50,000 phone calls at the same time** using very little memory. Programmers call this **Non-blocking Event-driven Architecture**.

---

## 9. How Does a Website Remember You? (The Visitor Badge & Cookies)

### Q: If the web is "stateless" (meaning it forgets you), how does Amazon remember what is in my shopping cart?
**Answer:**  
HTTP has **complete amnesia**. Every single time you click a button, the website sees you as a total stranger. It does not remember that you clicked something 2 seconds ago.

To fix this, websites use **Cookies**:

```
[ You (Visitor) ]                                    [ School Office ]
        │                                                    │
        ├──1. Hello, I am Ms. Sarah, the Math Teacher───────►│
        │                                                    │
        │◄──2. Welcome! Wear this VISITOR BADGE #402─────────┤
        │      (Your browser saves this Badge / Cookie)      │
        │                                                    │
        ├──3. I'd like to enter Room 12. [Flashes Badge #402]►│
        │◄──4. Access granted, Ms. Sarah!────────────────────┤
```

* When you log in, the server gives your browser a tiny piece of text called a **Cookie** (a digital Visitor Badge, like `badge_number = 402`).
* Your browser saves this badge.
* Every time you click a new page or add a book to your cart, your browser secretly shows the badge to the server: *"Here is request #2, and I'm Badge #402."*
* The server checks its clipboard: *"Ah, Badge #402 belongs to Ms. Sarah's cart. Here are her items!"*

---

## 10. What If You Never Log In? (Anonymous Visitors)

### Q: What if I visit a shopping site and never create an account? How does it still remember the shoes I put in my cart?
**Answer:**  
Even if you never give your name, the school office still hands you a **Temporary Guest Sticker**:
* The moment you step through the digital front door, the website quietly attaches a temporary cookie to your browser: `guest_id = xyz-99`.
* It links your shopping cart to that guest sticker number.
* As long as you don't close your browser or clear your cookies, you can browse 50 different pages and the website will keep all your items together!

---

## 11. The Great Mystery: Stateful TCP Carrying Stateless HTTP

### Q: Why do programmers say "TCP is stateful, but HTTP is stateless"? Isn't that a contradiction?
**Answer:**  
Think of a **telephone call** between a teacher and a student:

* **The Phone Line is Stateful (TCP):**  
  The phone company keeps the circuit active. Both phones are off the hook. Sound waves travel reliably. If there's static, the phone system cleans it up. The *connection* has state.
* **The Spoken Sentences are Stateless (HTTP):**  
  Suppose the student says over the phone:  
  * *Sentence 1:* "What is 2 + 2?" $\rightarrow$ Teacher replies: "4."  
  * *Sentence 2 (5 seconds later):* "Multiply that by 3."  
  If the teacher had complete amnesia, she would say: *"Multiply WHAT by 3? Who is this?"*  
  Each sentence is grammatically separate. To make sense, the student has to say: *"This is Johnny (Cookie). Take the previous answer 4 and multiply by 3."*

**The phone line stays connected (Stateful TCP), while each question asked over the line is treated as an independent request (Stateless HTTP).**

---

## 12. Can Two Teachers in the Same School Share a Connection?

### Q: If Teacher Alice and Teacher Bob are both sitting in the teacher's lounge using the school Wi-Fi, are they sharing a single TCP connection to Google?
**Answer:**  
**No! They can never share a connection.**

Think of the school's telephone system:
* The entire school has **one main public phone number** (the **Public IP Address**).
* But inside the school, every desk has an **Extension Number** (the **Port Number**):
  * Teacher Alice's desk is **Extension 101**.
  * Teacher Bob's desk is **Extension 102**.

When Alice calls Google, she creates a private phone line from `Extension 101 to Google`.  
When Bob calls Google, he creates a private phone line from `Extension 102 to Google`.

Because the extension numbers are different, Google treats them as two completely separate calls. Bob cannot speak into Alice's telephone handset! **Both teachers must make their own separate call and do their own polite greeting.**

---

## 13. Why Do We Need HTTP If We Already Have TCP?

### Q: If TCP is so great at delivering data, why did humans invent HTTP on top of it?
**Answer:**  
Because **TCP is just a blank conveyor belt**, while **HTTP is the organized shipping box with labels and instructions.**

If you only had TCP:
* The sender dumps a raw stream of letters on the conveyor belt: `0100100011101...`
* The receiver has no idea where one document ends and the next begins. It doesn't know who sent it, whether it's a picture or a text file, or what you want done with it!

**HTTP adds the labels and structure:**
* **What action do you want?** (`GET` means "please show me", `POST` means "please save this").
* **What kind of file is this?** (`Content-Type: image/png` means "draw this as a picture").
* **What language?** (`Accept-Language: English`).
* **Did it work?** Clear status numbers:
  * **200 OK:** "Everything went perfectly!"
  * **404 Not Found:** "I checked the library shelf, but that book doesn't exist!"
  * **500 Server Error:** "Sorry, the school computer crashed!"

---

## 14. How the Web Grew Up: HTTP/1 vs. HTTP/2 vs. HTTP/3

### Q: What is the difference between HTTP/1.1, HTTP/2, and HTTP/3?
**Answer:**  
Imagine you need to submit **50 homework assignments** to a professor:

```
HTTP/1.1 (The Single Pneumatic Tube)
[ You ] ====[ Assignment 1 ]======> [ Professor ]
(You must wait until Assignment 1 is completely reviewed before sending #2!)

HTTP/2 (The Partitioned Multi-Folder Tube)
[ You ] ====[ #1 | #2 | #3 | #4 ]==> [ Professor ]
(All 50 assignments fly through the SAME tube at the same time!)

HTTP/3 (The Express Courier Fleet over UDP)
[ You ] ──Courier A (Assignment 1)──► [ Professor ]
        ──Courier B (Assignment 2)──►
(If Courier A gets stuck in traffic, Courier B and C still arrive on time!)
```

1. **HTTP/1.1 (1999):** You had to send one assignment at a time down a single tube. If Assignment #1 was a giant science project that took forever to review, all other 49 assignments were stuck waiting behind it (called **Head-of-Line Blocking**).
2. **HTTP/2 (2015):** Programmers invented **Multiplexing**. You can slice all 50 assignments into tiny labeled cards and send them through the tube together. The professor reassembles them instantly.
3. **HTTP/3 (Modern Web):** In HTTP/2, if the single tube got clogged, everything froze. HTTP/3 abandoned the single tube (TCP) and replaced it with an express delivery fleet (**QUIC running over UDP**). If one packet gets lost in transit, none of the other files are delayed!

---

## 15. The Teacher's Desk: Understanding TCP Flow Control (The Receive Window)

### Q: What is the "TCP Receive Window"?
**Answer:**  
Imagine you are a teacher grading essays, and an eager student is standing next to your desk handing you papers:

* Your desk can only hold **5 papers at a time** (your **Buffer Memory**).
* You tell the student: *"My desk has room for 5 papers. Do not hand me more than 5 until I finish grading some!"*
* That available space (5 papers) is the **Receive Window (`rwnd`)**.

```
┌────────────────────────────────────────────────────────┐
│                  THE TEACHER'S DESK                    │
├────────────────────────────┬───────────────────────────┤
│   3 Papers being graded    │   2 Empty Spots Left      │
│   (Unread Buffer)          │   (= RECEIVE WINDOW / rwnd│
└────────────────────────────┴───────────────────────────┘
 ◄──────────────── Total Desk Capacity: 5 ───────────────►
```

#### What happens if the desk is completely full? (A "Zero Window")
If you are reading slowly and the desk fills up with 5 papers, you hold up your hand and shout: **"WINDOW = 0!"**
* The student freezes and **stops handing you papers immediately**.
* You grade 3 papers and put them away.
* You tell the student: *"I have room for 3 papers now!"* (A **Window Update**).
* The student resumes handing you papers.

This simple rule ensures that a super-fast computer never overwhelms and crashes a slower computer!

---

## 16. How Computers Multitask: The Event Loop

### Q: How can a single computer processor handle hundreds of things at once without freezing?
**Answer:**  
Imagine you are a teacher running a chemistry laboratory class with 30 students all by yourself:

* **The Bad Way (Blocking):** You walk over to Student 1, tell him to boil water for 10 minutes, and **stand there staring at the pot for 10 minutes** without moving. The other 29 students are ignored, chaos erupts, and nothing gets done.
* **The Event Loop Way (Non-blocking):**
  1. You tell Student 1: *"Start boiling the water. When the timer rings, raise your hand."*
  2. You immediately walk to Student 2 and inspect her test tube.
  3. You walk to Student 3 and explain a formula.
  4. Suddenly, Student 1's timer rings! His hand goes up (an **Event**).
  5. You finish your sentence with Student 3, walk back to Student 1, and inspect his boiling water.

This is the **Event Loop** used by web browsers and Node.js. It allows a single worker thread to juggle thousands of timers, downloads, and user clicks smoothly by never standing still and waiting!

---

## 17. Processes vs. Threads: Two Separate Classrooms vs. Two Teachers Sharing a Desk

### Q: What is the difference between a "Process" and a "Thread"?
**Answer:**  
This is one of the most famous questions in computer science!

```
┌───────────────────────────────────────────────────────────────────┐
│                      PROCESS 1 (Room 101)                         │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │   SHARED CLASSROOM (Blackboard, Bookshelf, Craft Table)     │  │
│  └─────────────────────────────────────────────────────────────┘  │
│         ▲                                       ▲                 │
│  ┌──────────────┐                       ┌──────────────┐          │
│  │   THREAD A   │                       │   THREAD B   │          │
│  │ (Teacher 1)  │                       │ (Teacher 2)  │          │
│  │ Private notes│                       │ Private notes│          │
│  └──────────────┘                       └──────────────┘          │
└───────────────────────────────────────────────────────────────────┘

                  [ SOUNDPROOF CONCRETE WALL ]

┌───────────────────────────────────────────────────────────────────┐
│                      PROCESS 2 (Room 102)                         │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │   SHARED CLASSROOM (Completely separate supplies & room)    │  │
│  └─────────────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────────┘
```

* **A Process is an Entire Classroom (with a locked door):**  
  Classroom 101 has its own blackboard, desks, and supplies. Classroom 102 down the hall has its own separate room.  
  * *Advantage (Safety):* If a student in Classroom 101 accidentally knocks over a can of paint, Classroom 102 is completely unaffected! This is why **Google Chrome uses a separate Process for each browser tab**. If one website crashes, only that tab closes—your whole computer doesn't crash.
* **A Thread is a Teacher inside that Classroom:**  
  Suppose Classroom 101 has two co-teachers working together: Teacher A and Teacher B.  
  * *Advantage (Speed):* They share the exact same room, blackboard, and books. If Teacher A writes a lesson plan on the blackboard, Teacher B can read it instantly without walking down the hall.  
  * *Disadvantage (Risk):* If Teacher A makes a catastrophic mess and sets the classroom on fire, **both teachers are in trouble!** If one thread crashes, the entire process dies.

---

## 18. A Tour of Computer Memory: What Does RAM Look Like?

### Q: When a program runs inside computer memory (RAM), how is that memory organized?
**Answer:**  
Think of computer memory as a well-organized school classroom:

```
High Memory
┌────────────────────────────────────────────────────────┐
│                      THE STACK                         │  ◄── Private Lesson Plan
│       (Your personal notebook for current tasks)       │      (Rapidly written and discarded)
│                           │                            │
│                           ▼ (Grows Downward)           │
│                                                        │
│                           ▲ (Grows Upward)             │
│                           │                            │
│                      THE HEAP                          │  ◄── The Big Craft Table
│    (Large shared tables for dynamic student projects)  │      (Objects created as needed)
├────────────────────────────────────────────────────────┤
│                 GLOBAL DATA & BSS                      │  ◄── The School Supply Closet
│     (Shared supplies available to everyone all day)    │      (Permanent reference charts)
├────────────────────────────────────────────────────────┤
│                    TEXT (THE CODE)                     │  ◄── The Painted Wall Rules
│      (The official curriculum rules painted on wall)   │      (Read-only; cannot be changed!)
└────────────────────────────────────────────────────────┘
Low Memory
```

1. **Text (The Rules painted on the wall):** The computer code itself. It is marked **Read-Only** so nobody can accidentally rewrite the rules while the class is running.
2. **Global Data (The Supply Closet):** Information that needs to stay around all day and be shared by everyone (like the school calendar).
3. **The Heap (The Big Craft Table):** When students build large, messy science models that take up irregular space, they build them on the open craft table. When they finish, they clean up the space. (If they forget to clean up, you get a **Memory Leak**!).
4. **The Stack (The Teacher's Pocket Notebook):** Where you jot down quick temporary notes: *"Call parent at 2:00 PM."* Once the call is done, you flip the page and forget it. It is lightning-fast, highly structured, and automatically cleaned up.

---

## 19. Bonus Everyday Questions

### Q: What is a "Stack Overflow"?
**Answer:**  
Imagine your pocket notebook only has **50 pages**. You tell yourself: *"Before I do Task 1, I must do Task 2. But before Task 2, I must do Task 3..."*  
If you write tasks in an infinite loop, your notebook fills up, you run out of pages, and you drop the book in frustration! In a computer, when a function calls itself infinitely, the **Stack** runs out of memory and crashes into a safety barrier. That is a **Stack Overflow**.

### Q: What is a "Deadlock"?
**Answer:**  
Imagine two kindergarten students working on an art project:
* Little Tommy is holding the **Scissors**, but he needs the **Glue** to continue.
* Little Sally is holding the **Glue**, but she needs the **Scissors** to continue.
* Neither student is willing to share until they get what they want.  
Both children sit there staring at each other forever. In programming, when two threads each hold a lock the other thread needs, it is called a **Deadlock**, and the computer freezes!

### Q: Why does the internet sometimes feel slow even when you have "Fast Wi-Fi"?
**Answer:**  
Because your home Wi-Fi is only the driveway of your house!  
Even if your driveway is paved with gold, if the highway to the website's server has traffic jams (congested routers), road construction (broken undersea cables), or the destination server's receptionist is overwhelmed by millions of other visitors, your connection will still feel slow.

---

## 🌟 Congratulations!
You now understand:
* What happens when you type a website name.
* How computers speak politely using TCP handshakes.
* Why HTTPS keeps your secrets safe from prying eyes.
* How servers like Nginx multitask using smart event loops.
* How memory and multi-core processors organize their work.

You have mastered the foundational concepts of modern computer networking and operating systems!

