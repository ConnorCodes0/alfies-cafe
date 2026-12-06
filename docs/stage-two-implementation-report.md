# Project Overview

**Project title:** Alfie’s Café Menu and Management System

The intention of this software application is to speed up and improve efficiency regarding customers ordering food and the management of menu items within a café, currently the café has seen a large growth in the number of customers and their traditional system of ordering from the till alone is causing a back log and reducing customer turnaround time. The system being proposed will allow customers to remain seated at their table and simply scan a QR code which will provide access to the menu, allowing them to easily view, select and checkout items without the need to form a queue or stand at the till.

| **ID** | **Intended Users** | **Use of The System**                                                                                                                                             |
|--------|--------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 1      | Customers          | General customers of the café will be the primary users of this application, they will use it to browse the menu, select items and checkout.                      |
| 2      | Café Manager       | The café manager will utilise this application as the system admin, they will be able to add, update and remove menu items and view data related to the business. |
| 3      | Café employees     | Employees will utilise the app to view orders and will help struggling customers in understanding the intended process flow.                                      |

*Table 1: Intended Users*

The above Table 1: Intended Users provides a short list of the applications main intended user base, it outlines the user and their main expected usage of the implemented system.

## Main Functionality

The list below presents a simple overview of the main intended functionality of the finished application:

- Allow users to scan a QR code from their table.

- Open the web application, providing the user with the digital menu.

- Allow users to view details and dig into each menu item.

- Allow menu items to be added or removed from the basket.

- Allow basket items to be updated.

- Allow the user to checkout their basket.

- Send order details to the cafés internal POS system.

- System admins can access a secure admin interface to add, update and remove menu items.

## Summary of The Approved Design

The approved design from stage one of this project identifies key stakeholders, use cases, functional and non-functional requirements and provides an in-depth overview of the system architecture. It provides accurate figures illustrating a multitude of relevant UML diagrams providing an insight into the applications internal processes, both how they should be structured and behave and how the internal parts will communicate and function with the external actors of the system. As this project is AI-Assisted it provides details on how and why AI was used throughout the design processes and gives evidence to support that the outputs were tested and critically evaluated before being accepted.

# Implementation Planning

## Preparation Overview

This section provides an overview of how we plan to implement the approved design into a full working application which aligns with the agreed requirements, due to the UI design section not being completed the back-end implementation was planned first. During evaluation of the design some gaps have emerged, the gaps include the client asking for six different requirements but the data dictionary only accounting for three, this has been concluded as a design choice as the client’s original categories include four food related items which have been narrowed down into one.

## Programming Languages

| ID | Option | Strengths | Weaknesses |
|----|--------|-----------|------------|
| **Backend** | | | |
| 1 | Python **(Chosen)** | Has a built-in decimal type for handling currency to ensure accurate prices, sub-totals and totals.<br>Pytest is a mature testing tool allowing for accurate and fast testing.<br>Payment services such as Stripe provide an official Python library. | Not the fastest language when applications grow large. |
| 2 | JavaScript (NodeJS) | Would mean one language would be used across the system.<br>Great at handling many connections. | Does not have a built-in decimal type so a library would need to be used.<br>Testing and database tools are more fragmented compared to Python. |
| 3 | C# (.NET) | Great for large enterprise applications.<br>Fast and good performance. | Requires a large amount of boilerplate coding which isn't useful for a small café app.<br>The setup is complex. |
| **Frontend** | | | |
| 4 | TypeScript and React **(Chosen)** | Easily works with the browser which is essential.<br>No install is required when you scan the QR code.<br>React can automatically update the basket totals without browser refresh. | Requires more setup compared to vanilla JavaScript |
| 5 | Vanilla JavaScript | Simple setup.<br>Works with the browser and allows DOM manipulation | Does not provide strict type checking. |
| 6 | Native Mobile App | Better smoother interface and interactions.<br>Good for a large franchise company.<br>Provides better offline handling. | Requires an install to use which goes against the requirements needing it to load from a QR.<br>Does not provide browser support which also fails the functional requirements. |
| **Server** | | | |
| 7 | PostgreSQL **(Chosen)** | Relational database which will easily handle the expected data.<br>Good at handling constraints. | |
| 8 | MongoDB | Data is stored in a JSON native format which is how it is needed for the frontend and used by TypeScript. | Is a non-relational database but the app uses relational. |

*Table 2: Programming Language Options*

The Table 2: Programming Language Options above provides a list of different backend, frontend and database languages which were considered for this project. Each option is provided with its strengths and weaknesses in relation to the applications needs and the design functional and non-functional requirements.

Ultimately as indicated within the table using the **(Chosen)** keyword, for backend, Python has been chosen as it provides the best overall benefits including the built-in decimal type for currency totals and its ease of implementation compared to other options such as C# (ID3) which have a more complex setup process and overall is not best suited for smaller applications.

For the frontend it has been concluded that TypeScript using the React library works best due to its browser compatibility and the ability to update the basket totals and content without a browser refresh, using JavaScript (ID5) is a valid option however TypeScript provides type checking. Building a native application using flutter, Kotlin or swift was deemed unsuitable as although it provides better offline handling and provides users with a greater interface and interaction experience, it requires an app install upon the QR code from being scanned and is not supported on browsers, both of which are requirements outlines within the approved design. Although this could be the better choice if the café franchised and became a large business with many locations to allow users to simply open their pre-installed apps like the Wetherspoons application (Wetherspoons, 2024).

For the database, PostgreSQL has been chosen as it is simple to use and provides good constraint handling compared to an alternate option such as MySQL, MongoDB was not chosen as it is a non-relational database management system and the data used is relational although it would provide the data in a JSON format which is how the frontend TypeScript will use it.

# Software Implementation

## Code Generation

### Step 0: Environment Setup

The initial step to develop this application is to generate a functional and appropriate code environment, this environment must facilitate the backend, frontend and database architecture as proposed within the design. During this step a GitHub repository was also created which will be used for version control and code management.

The prompt used to assist in the environment setup was as follows:

“You are the lead developer of a bespoke software company tasked with the development of a small café business’s new menu management and ordering system application, to begin, use the provided approved design specifications and generate a step-by-step installation and setup guide to prepare the coding environment including the backend, frontend and database setup”

Using this prompt, the AI (Claude) generated an appropriate guide including information and instructions for setting up a new GitHub repo and cloning it within VS Code, it provided information on the necessary dependencies and tools needed and generated accurate bash commands to be used within the terminal to both install and set them up. Following the instructions provided the environment has now been setup with a working React (Vite) frontend and database connections setup using Postgres and Docker.

For this particular step, no changes were made although there were some areas which needed extra prompting, for example when attempting to setup and install react and run the application an error kept occurring, this led to some debugging and ultimately discovering that the version of Node.js installed was not suitable resulting in a newer version being installed which in turn fixed the error and the application ran as intended.

# AI-Assistance Throughout Implementation

> _To be written._

# Critical Evaluation

> _To be written._

# Testing

> _To be written._ Notes for this section are below.

## Non-functional testing (Phase 9, draft notes)

Scripts and full results: `tests/nfr/README.md`. All runs used a local production-style stack
(one uvicorn worker, Postgres in Docker, fake payment provider, stub POS), so the figures are
indicative of the code, not of the final hosting.

| NFR | Method | Result |
|---|---|---|
| NFR1, NFR4 | Locust, 50 simulated customers for 5 minutes doing the whole order journey | 23,559 requests, 0 failures, p95 300 ms; add-to-basket p95 230 ms |
| NFR2 | SQL integrity check after the load test; pytest with 8 threads adding to one basket on separate connections | 0 violations across 1,756 orders; no lost updates |
| NFR3 | Playwright on Chromium with Lighthouse's "Slow 4G" profile and 4× CPU slowdown | menu usable in 1.9–2.6 s (limit 3 s) |
| NFR6, NFR10 | Playwright at 360, 768 and 1280 px | No sideways scrolling; one tap target too small (header café name, 27 px), fixed to 44 px |
| NFR7, NFR8 | pytest: security headers, every admin route refuses anonymous requests, strong `SECRET_KEY` and no fake payments in production; pip-audit and npm audit | All pass; no known vulnerabilities in the Python lock file or the frontend runtime packages |
| NFR11 | Playwright core flow on Chromium, Firefox, WebKit, Pixel 7 and iPhone 15 emulation | All pass. Real Safari/iPhone and real Edge still to check by hand |
| NFR12 | Privacy notice page linked from checkout; daily job anonymising customer details after 12 months; pytest scanning the logs of a full checkout for the customer's details | All pass. The café must confirm the wording and the retention period |
| NFR5 | Usability test with 3–5 first-time users (task: "order a drink and a cake for table 3 and pay") | Manual, not yet done |

# Requirements Verification

> _To be written._

# Reflection

> _To be written._

# Conclusion

> _To be written._

# References

> _To be written._
