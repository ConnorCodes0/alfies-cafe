> **Note:** The figures below are the images exported for the submitted Stage One document. The editable Mermaid sources in [`diagrams/`](diagrams/README.md) are the current versions and are what the implementation follows. Where they differ, the Mermaid source wins (see the diagrams README for a list of differences).

# Project Overview

## Description

My client owns a café restaurant, Alfie’s Café, and is looking to improve and speed up their food ordering process, as it stands, they follow the standard traditional setup where customers order food through a front of house employee at the till. To improve and speed up this process, Alfie’s Café is hoping to implement a web app which allows customers to order their food directly from their tables. This app will provide customers with a place to browse the menu, order food, pay for their food and leave ratings on specific menu items.

During peak service hours the café currently struggle to quickly and efficiently take and process all the customers’ orders leading to a large queue throughout the building, this project will solve this issue reducing the total number of customers ordering at the physical till as they will instead use the web app by scanning a QR code displayed on each table.

## Objectives

The below objectives will outline the main expected outcomes of this project.

- Allow users to browse menu items including food, drink and merchandise.

- Allow users to add items from the menu to a basket within the app.

- Allow users to view and checkout their basket.

- Allow users to rate menu items once they have ordered them.

## Project Scopes

### In Scope

This project intends to implement features such as basket functionality allowing users to add and remove items from their basket, a payment system allowing users to checkout and pay for the contents of their baskets, search functionality to provide the ability to search through menu items and filtering so that they can filter the menu by category. The expected main user interactions will be clicking into specific menu items to view more details, adding menu items to the basket, removing menu items from the basket, checking out and paying.

With regards to data which will be handled, the app will hold user data such as their names, emails and their phone numbers. It will handle in app data such as food menu items, including information on whether each item is available and their average user rating.

### Out of Scope

Features which will not be implemented for this project include a sign up/log in process, the ability for users to create custom menu items. Within future versions of the app some features may be added such as the ability for users to view and re-order past orders and the ability to add and remove additional items to existing menu items (allergens can be removed via requesting in the checkout notes from initial release).

## Stakeholders and Users

The below Table 1: Stakeholders and Users, provides details on what stakeholders and users will be interacting and or influencing the project application, it will outline who they are, what their role is in relation to the project and what they will require of the application.

| **ID** | **Stakeholder/User** | **Role**     | **Required needs**                                                 |
|--------|----------------------|--------------|--------------------------------------------------------------------|
| 1      | Café manager         | System admin | Add, update and remove menu items.                                 |
| 2      | Customer             | Primary user | Browse menu items, add and remove items from the basket, checkout. |
| 3      | Café employees       | Primary user | View orders, help customers with ordering via the app.             |

*Table 1: Stakeholders and Users*

# Requirements Engineering

## Client Clarification

Initial discussions with the client provided this project with its overall objectives, stakeholders and expected behaviours. To solidify the requirement and ensure any potential gaps are made clear, the client was given questions, these questions were thought and generated with the use of AI. The prompt given included the above section informing the agent about the project description, objectives and success criteria, clarification on what is in scope and what is out of scope and the apps stakeholders and users.

The AI agent successfully generated a list of 71 questions to ask the client, some of these questions were not relevant or needed and were therefore not used, the below Table 2: Initial Requirement Questions for Client illustrates the questions which were picked due to their relevance and importance, some questions have been adjusted and or combined.

| **ID** | **Question**                                                                                                                                 | **Client Answer**                                                                                                                                          |
|--------|----------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 1      | Which customer details are mandatory during the checkout process?                                                                            | Their name and email are required; their phone number is optional                                                                                          |
| 2      | Will customers need to provide their table number manually, or will each table's QR code automatically identify their location?              | The tables QR code will provide the table number for the user.                                                                                             |
| 3      | What categories should be available within the menu?                                                                                         | Breakfast, Lunch, Light bites, Drinks, Cakes and Pastries and Café Merchandise                                                                             |
| 4      | What information should be displayed when a customer selects a specific menu item?                                                           | An image of the item, its name, a concise description, its price and its average rating in the form of a 1 – 5-star rating illustration.                   |
| 5      | Should unavailable menu items remain visible on the menu, or should they be hidden?                                                          | Items should remain visible but provide a strong identifier that it is currently unavailable to prevent customer confusion.                                |
| 6      | Should a user be able to input multiple instances of the same item into their basket and should they be able to update the count once added? | Yes, the customer should be able to add multiple instances and update that number once added.                                                              |
| 7      | Should customers be able to add special instructions or dietary requests to individual items?                                                | Customers should be provided with a notes text area during the checkout period with a statement indicating to add any food update such as allergens etc.   |
| 8      | Which payment methods should the application support?                                                                                        | The app should support regular credit/debit card, PayPal, apple pay and google pay. If users want to pay cash, they must order at the till.                |
| 9      | How should customers receive confirmation of their order?                                                                                    | A Confirmation screen should appear providing their order number and total price and they should be sent a confirmation email including a digital receipt. |
| 10     | Will the café manager require a password-protected administrative interface?                                                                 | Yes, there must be security to prevent non authorised people from accessing the admin page.                                                                |
| 11     | Should the café manager be able to temporarily disable menu items without deleting them?                                                     | Yes, items should be able to be disabled and hidden from users without being deleted.                                                                      |
| 12     | Are there any existing systems within the café that the application needs to integrate with?                                                 | Yes, the app must integrate with our current POS system to accept, display and allow updates to the customer orders.                                       |
| 13     | Approximately how many customers are expected to use the application simultaneously during peak service hours?                               | During peak service hours it is expected that there can be up to 50 customers attempting to use the system at the same time.                               |
| 14     | What should happen if the customer closes or loses connection to the app while making an order?                                              | The app should save a user’s progress, ensuring that when connection is regained, they have not lost any progress with their order.                        |
| 15     | What devices are customers most likely to use when accessing the application?                                                                | In most cases customers will be using their mobile phones to access the application.                                                                       |

*Table 2: Initial Requirement Questions for Client*

## User Needs

### Customers

- Customers will need to easily and quickly access the web app via scanning a QR code.

- Customers must be able to browse menu items and must be able to drill into each item to view details.

- Customers must be able to add, remove and update items to their basket including its quantity.

- Customers must be able to successfully checkout their order.

- Customers must be able to review any items they ordered once the order is complete.

### Employee

- Employees must be able to view current orders from there POS system.

- Must be able to, using their POS system, amend orders.

- Must be able to, using their POS system, cancel orders.

- Must be able to view the table number of the order.

### Manager

- Must be able to access a separate admin interface.

- Must be able to add new menu items.

- Must be able to update current menu items including their price.

- Must be able to delete menu items.

- Must be able to disable menu items.

## Functional Requirements

Functional requirements are needed features and expected outputs from the system that is required for the project to be considered a success, to establish and ensure all functional requirements had been accurately considered and outlined a prompt was created and given to AI to generate an in-depth list of these requirements.

The generated output from this prompt was then evaluated and all functional and non-functional requirements which meet the expectations have been extracted and, in some cases, modified, the below Table 3: Functional Requirements shows each functional requirement and its level of priority following the MoSCoW prioritisation method (Wikipedia, 2026)

| **ID** | **Functional Requirement**                                                                                                                                 | **Priority** |
|--------|------------------------------------------------------------------------------------------------------------------------------------------------------------|--------------|
| 1      | The system shall allow customers to access the web application by scanning a QR code displayed on their table.                                             | Must         |
| 2      | Each QR code should provide a reference which the system uses to automatically detect the user’s table.                                                    | Must         |
| 3      | The system shall display a digital menu containing the café's available food, drink and merchandise products.                                              | Must         |
| 4      | The system shall allow customers to select individual menu items to view additional information.                                                           | Must         |
| 5      | Each menu item's detail page shall display its name, image, concise description, price and average customer rating using a 1–5-star illustration.          | Must         |
| 6      | The system shall identify items that are temporarily unavailable and prevent customers from adding them to their baskets.                                  | Must         |
| 7      | The system shall allow customers to search menu items by their names or relevant keywords.                                                                 | Must         |
| 8      | The system should provide an appropriate message when a search or filter produces no matching results.                                                     | Should       |
| 9      | The system could display recommended or popular menu items to help customers discover products.                                                            | Could        |
| 10     | The system shall allow customers to add and remove menu items to a shopping basket.                                                                        | Must         |
| 11     | The system shall allow customers to add multiple quantities of the same menu item to the basket and update the quantity after being added.                 | Must         |
| 12     | The system shall display the item name, unit price, quantity and subtotal for each basket entry.                                                           | Must         |
| 13     | The system shall automatically calculate and update the total cost of the basket whenever its contents change.                                             | Must         |
| 14     | The system shall prevent customers from checking out with an empty basket.                                                                                 | Must         |
| 15     | The system shall provide a checkout page where customers can review their selected products and final order total.                                         | Must         |
| 16     | The system shall provide a notes text area where customers can enter special requests, dietary requirements or allergen-related information.               | Must         |
| 17     | The system shall both allow support payment using credit/debit cards and integrate with a secure online payment provider to process customer transactions. | Must         |
| 18     | The system shall provide a separate, protected administrative interface for the café manager where they can add, remove and disable menu items.            | Must         |
| 19     | The system should request confirmation before permanently deleting menu items.                                                                             | Should       |
| 20     | The system shall integrate with Alfie’s Café's existing POS system and should automatically send paid orders to the POS for processing.                    | Must         |

*Table 3: Functional Requirements*

The Table 3: Functional Requirements above provides a list of all the functional requirements needed for the successful implementation of the software solution. These requirements, provided with the assistance of AI have been evaluated and processed and assigned a priority status following the MoSCoW method.

## Non-Functional Requirements

Non-functional requirements are used to illustrate quality attributes of a system such as performance, usability, reliability, etc. As this project is to create a food ordering system a large emphasis has been placed on providing good performance, reliability for users and compatibility with the current process. The Table 4: Non-Functional Requirements outlines each non-functional requirement for this system and its priority status based on the MoSCoW method.

| **ID** | **Non-Functional Requirement**                                                                                                                                                   | **Priority** |
|--------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|--------------|
| 1      | The application shall support a minimum of 50 simultaneous active customer sessions without system failure or significant service degradation.                                   | Must         |
| 2      | The system shall remain responsive and preserve correct order data when 50 customers simultaneously browse, modify baskets or submit orders.                                     | Must         |
| 3      | The menu should load within 3 seconds of the user scanning the QR code under normal mobile-network test conditions.                                                              | Should       |
| 4      | Selected items should be added to the basket within 1 second for at least 95% of user interactions.                                                                              | Should       |
| 5      | The application shall provide a clear, consistent and easy-to-navigate interface that allows first-time customers to place an order without prior training.                      | Must         |
| 6      | The user interface shall be optimised primarily for smartphone use and shall provide consistent navigation between the menu, item details, basket and checkout screens.          | Must         |
| 7      | The application shall restrict access to the administrative interface to authenticated, authorised users.                                                                        | Must         |
| 8      | The application shall use a payment integration that meets the applicable PCI DSS requirements and shall not unnecessarily store or process raw payment card details.            | Must         |
| 9      | The application shall maintain the integrity of basket, order and payment records during recoverable system errors and temporary network failures.                               | Must         |
| 10     | The application shall use a responsive layout that adapts to commonly used smartphone, tablet and desktop screen sizes.                                                          | Must         |
| 11     | The application shall support current stable versions of major browsers, including Google Chrome, Safari, Microsoft Edge and Firefox, where the required features are available. | Must         |
| 12     | The application shall handle personal information in accordance with applicable UK data protection legislation, including UK GDPR and the Data Protection Act 2018 as amended.   | Must         |

*Table 4: Non-Functional Requirements*

## Use Case

The below table provides the use cases for each system process based on the functional requirements in the above Table 3: Functional Requirements. The use cases provide illustration on the process actor, the resulting goal, any preconditions which must be met before it can happen, the trigger which initiates the process and a step-by-step success scenario.

| **ID** | **Name**                              | **Actor**     | **Goal**                                              | **Preconditions**                                                                        | **Trigger**                                  | **Success Scenario**                                                                                                                        |
|--------|---------------------------------------|---------------|-------------------------------------------------------|------------------------------------------------------------------------------------------|----------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------|
| 1      | Access Application via QR Code        | Customer      | Access the ordering application from a table.         | Smartphone with QR scanning; valid table QR code.                                        | Customer scans the table QR code.            | 1\. Customer scans QR code. 2. Browser opens the application. 3. Digital menu appears.                                                      |
| 2      | Automatically Identify Customer Table | Customer      | Associate an ordering session with the correct table. | Customer has scanned a valid table QR code.                                              | Application receives the QR table reference. | 1\. System reads the reference. 2. Identifies the table. 3. Associates it with the ordering session.                                        |
| 3      | View Menu Item Details                | Customer      | View product information before purchasing.           | Digital menu is displayed.                                                               | Customer selects a menu item.                | 1\. System retrieves item details. 2. Shows name, image, description, price and average 1–5-star rating.                                    |
| 4      | View Unavailable Menu Items           | Customer      | Know which items cannot be ordered.                   | An item is marked unavailable.                                                           | Customer views or tries to add the item.     | 1\. System checks availability. 2. Labels item unavailable. 3. Prevents adding it to basket.                                                |
| 5      | Search Menu Items                     | Customer      | Find products by name or keyword.                     | Digital menu is accessible.                                                              | Customer enters a search term.               | 1\. System searches the catalogue. 2. Displays matching items. 3. Customer may select a result.                                             |
| 6      | Add Item to Basket                    | Customer      | Add an available item to the basket.                  | Customer has selected an available item.                                                 | Customer selects Add to Basket.              | 1\. System checks availability. 2. Adds item. 3. Updates basket contents and total.                                                         |
| 7      | Remove Item from Basket               | Customer      | Remove an unwanted basket item.                       | Basket contains at least one item.                                                       | Customer selects Remove.                     | 1\. System identifies item. 2. Removes it. 3. Recalculates the total and displays basket.                                                   |
| 8      | Update Item Quantity                  | Customer      | Adjust the quantity of a selected product.            | Selected product is in basket.                                                           | Customer changes its quantity.               | 1\. System updates quantity. 2. Recalculates item subtotal. 3. Recalculates basket total.                                                   |
| 9      | Review Order at Checkout              | Customer      | Check items and total before payment.                 | Basket contains at least one item.                                                       | Customer selects Checkout.                   | 1\. System opens checkout. 2. Displays selected items, quantities, prices and final total.                                                  |
| 10     | Pay for Order                         | Customer      | Pay securely with a credit/debit card.                | Customer has reached checkout; mandatory customer information TBD within validated list. | Customer initiates card payment.             | 1\. System initiates secure provider payment. 2. Customer supplies card details. 3. Provider authorizes payment. 4. System records success. |
| 11     | Access Administrative Interface       | Café Manager  | Securely access menu administration.                  | Manager possesses authorized credentials.                                                | Manager opens admin interface.               | 1\. System requests authentication. 2. Manager enters credentials. 3. System verifies authorization and grants access.                      |
| 12     | Add Menu Item                         | Café Manager  | Add a new product to the menu.                        | Manager is authenticated.                                                                | Manager selects Add Menu Item.               | 1\. System opens creation form. 2. Manager enters product details. 3. System saves item according to availability settings.                 |
| 13     | Delete Menu Item                      | Café Manager  | Remove a product from the active menu.                | Manager authenticated; item exists.                                                      | Manager selects Delete.                      | 1\. Manager selects item. 2. System requests confirmation if implemented. 3. System deletes item from active menu.                          |
| 14     | Disable Menu Item                     | Café Manager  | Make an item temporarily unorderable.                 | Manager authenticated; item exists.                                                      | Manager chooses Disable.                     | 1\. System changes availability status. 2. Customers cannot add item to basket.                                                             |
| 15     | View Customer Orders in POS           | Café Employee | See received orders and associated table numbers.     | Paid order successfully transferred to POS.                                              | Employee opens POS order interface.          | 1\. POS displays orders. 2. Employee selects one. 3. Views order details and table number.                                                  |

*Table 5: Use Cases*

## Requirements Traceability 

The below Table 6: Traceability Matrix provides a list of each use case and the required UML diagram needed to implement its design, the point of this matrix is to demonstrate how each requirement fits into the software design. Within the table it each row directly correlates with a specific use case from the Table 5: Use Cases, providing insight into the category of logic which that requirement fits into and the expected diagram which will be used to illustrate it.

| **ID** | **Use Case** | **Design Component** | **UML Diagram**  |
|--------|--------------|----------------------|------------------|
| 1      | UC-1         | UI Design            | Activity diagram |
| 2      | UC-2         | System Logic         | Sequence diagram |
| 3      | UC-3         | UI Design            | Sequence diagram |
| 4      | UC-4         | Availability logic   | Activity diagram |
| 5      | UC-5         | Search logic         | Sequence diagram |
| 6      | UC-6         | Basket logic         | Sequence diagram |
| 7      | UC-7         | Basket logic         | Sequence diagram |
| 8      | UC-8         | Basket logic         | Activity diagram |
| 9      | UC-9         | Checkout logic       | Activity diagram |
| 10     | UC-10        | Checkout logic       | Sequence diagram |
| 11     | UC-11        | Authentication logic | Sequence diagram |
| 12     | UC-12        | Admin logic          | Activity diagram |
| 13     | UC-13        | Admin logic          | Activity diagram |

*Table 6: Traceability Matrix*

# System Analysis and Modelling 

## System Context Diagram

![](images/stage-one/image3.png)

*Figure 1: System Context Diagram*

> Mermaid source: [`diagrams/01-system-context.mmd`](diagrams/01-system-context.mmd)

The system context diagram provided in Figure 1: System Context Diagram above has been developed using the approved requirements and provides a high-level overview on the system boundary and illustrates how the internal and external aspects of the software will interact with one another.

The diagram represents a single system boundary, the web ordering system and provides the main customer processes such as QR code table identification, digital menu item details, the shopping basket functionality and the checkout process. It identifies two external actors which are the customer and the café manager, the customers will interact with the QR code process, browse the menu, add/remove items from their shopping baskets and complete the checkout process. The manager will access through a separate secure interface using an authorisation process so that they can add, remove and disable items from the menu.

The diagram also identifies two external systems, the cafés existing POS system and the payment service. It details that the application must interact with the current POS system to process and provide order details for the employees and the process between the payment services to provide card transactions.

## Use Case Diagram

![](images/stage-one/image4.png)

*Figure 2: Use Case Diagram*

> Mermaid source: [`diagrams/02-use-case-diagram.mmd`](diagrams/02-use-case-diagram.mmd)

The above Figure 2: Use Case Diagram represents the proposed system for Alfie’s Café, it includes the system boundary, identified via the white rectangle area with all system functions presented within. The diagram identifies that the four external actors using the system; Customer, Café manager, the cafes current POS system and the third-party payment service provider.

It demonstrates when certain use cases use others with the \<\<include\>\> relationship such as identifying the users table number when they scan the tables QR code. The \<\<extend\>\> relationship has been used to identify optional use cases which are used only under specific conditions, such as a user leaving dietary notes before reviewing their basket and checking out.

## Activity Diagram

![](images/stage-one/image5.png)

*Figure 3: Activity Diagram for Main Workflow*

> Mermaid source: [`diagrams/03-activity-main-workflow.mmd`](diagrams/03-activity-main-workflow.mmd)

The above Figure 3: Activity Diagram for Main Workflow provides the activity diagram for the main application workflow, including the customer interactions, the internal processes and external integrations with the payment services and POS system.

The diagram begins with the user scanning a QR code on their table to open the application and identify their table number, it correctly illustrates the basket processes ensuring checkout can only be completed if a non-empty basket is present and basket details such as totals are updated upon any modification.

![](images/stage-one/image6.png)

*Figure 4: Activity Diagram for Admin Workflow*

> Mermaid source: [`diagrams/04-activity-admin-workflow.mmd`](diagrams/04-activity-admin-workflow.mmd)

Figure 4: Activity Diagram for Admin Workflow above provides an activity diagram for the admin workflow, illustrating the start, end and all application processes. It illustrates the security requirements Table 4: Non-Functional Requirements ID7 showing that only authorised users will be allowed access to the internal admin functions and provides correct workflows for the addition, removal and temporary disabling of menu items.

# Software Architecture and Design

## Architectural style

For this web app the proposed software would be best suited to a client-server architecture providing a layered and modular approach built from three layers, presentation, business logic and data, this approach is best suited for this application due to its relatively small size, only being used by a single café and having to integrate with two external systems, the cafes POS system and a secure online payment service provider.

The Presentation tier would include the main customer facing application interfaces such as the digital menu, basket and the checkout interface, this layer would also include the admin interface for manager access to allow the addition, removal and temporary disabling of menu items.

The business logic layer will manage the internal functionalities including table identification, basket calculations when any items are added, removed or updated, validating the checkout process and processing the customers’ orders ensuring these processes are done under the hood and separated from the user interface. This layer will also hold all the logic responsible for handling communication with the external services (the POS system and payment service providers). The data tier would maintain and support the data including storing and retrieving the menu and all the included items, it will store the basket details and the order information.

It is important that the systems proposed requirements are supported by the chosen architecture style, the client-server architecture style provides the most appropriate approach supporting each requirement, for example the table identification through the QR code Table 3: Functional Requirements ID2 is supported as the application/business layer will interpret the table number via the provided table reference identifier once the user scans their tables unique QR code, the presentation layer supports the display of the digital menu, basket and admin interfaces, authentication and authorised access is enforced by the business layer providing security against unauthorised users from accessing the admin only interface and processes associated within.

Separating the application into three clearly defined layers ensuring responsibilities are dispersed will improve the overall maintainability of the system, doing this will ensure developers can modify, create fixes and extend a single part of the application without unintentionally and unnecessarily affecting another. For example, if a change is needed to the presentation layer it can be achieved without touching any logic within the business layer. The separation of responsibilities will also greatly improve debugging and testing across the application, when an issue occurs regarding the basket calculations the developer can search and debug only the business layer rather than needed to search and test the whole application.

While choosing which architectural style to use, a microservices architecture was considered, this approach was ultimately not chosen as it was concluded that it would create more complexity which was not justifiable for a small web application providing services to a max concurrent user base of 50 users. As the café expends using a microservices architecture could prove beneficial but for its current size it is not.

## Architecture diagram

![](images/stage-one/image7.png)

*Figure 5: Software Architecture Diagram*

> Mermaid source: [`diagrams/05-software-architecture.mmd`](diagrams/05-software-architecture.mmd)

The above Figure 5: Software Architecture Diagram provides an overview of the application architecture. It demonstrates how the chosen client-server architecture style separates the application separate layers, the presentation layer, which is responsible for all web-based interfaces, the business layer responsible for logic such as basket operations, menu management and checkout processing, and the data layer responsible for managing the retrieval and storage of information such as the menu items.

## Component Responsibilities 

| **ID** | **Component**                          | **Responsibility**                                                                                                                                                                   | **Inputs**                                                                                  | **Outputs**                                                                                  |
|--------|----------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------|
| 1      | QR Code & Table Identification         | Automatically identifies the customer's table using the reference provided by the scanned QR code.                                                                                   | QR code table reference                                                                     | Table number associated with the provided reference                                          |
| 2      | Menu Management Service                | Retrieves and displays menu items and their details, supports search functionality, and manages item availability. Allows authorised managers to add, remove and disable menu items. | Menu requests, search keywords, item selections and authorised administrative changes.      | Menu item details, search results and updates to items                                       |
| 3      | Basket & Checkout Service              | Manages basket, calculates total, prevents disabled items from being added                                                                                                           | Selected items, quantities, any changes to basket, checkout requests                        | Updated basket contents, calculated totals, and order summary                                |
| 4      | Order Management Service               | Coordinates card payments through the external payment provider and submit successfully paid orders to the existing café POS system.                                                 | Confirmed checkout details, order total, table reference, customer notes and payment status | Payment requests, payment results, order records and paid orders submitted to the POS system |
| 5      | Authentication & Authorisation Service | Authenticates café managers and restricts access to the admin interface                                                                                                              | Manager authentication information                                                          | Authentication results and access permissions                                                |

*Table 7: Component Responsibilities*

The Table 7: Component Responsibilities above provides five components and illustrates how they correspond to the applications business layer as shown in Figure 5: Software Architecture Diagram.

## Design Principles

Throughout this projects design lifecycle multiple relevant design principles will be applied such as maintainability, encapsulation and reusability. Using the proposed layered architecture, maintainability will be used by separating the application into the three layers presentations, business and data, both this and the further separation of the business layer into individual components such as basket & checkout Table 7: Component Responsibilities (ID4) and Order management (ID3) will allow for easier modification of the application.

For example, if a developer wanted to update and potentially integrate a new payment service provider, they would be able to easily extend the applications functionality within the business layer without affecting anything within the presentation or data layer.

Encapsulation is the principle of ensuring an applications internal data remains hidden while exposing interfaces to users. For this system, encapsulation will be used throughout by keeping logic and interface separate. For example, if a user were to make an update to the basket, they would interact with the interface however the request would be sent and handled inside of the basket and checkout component.

Components throughout the application will be designed in such a way to promote reusability and reduce code duplication, for example the authorisation component will house all business logic regarding authenticating users and managing access, this component will then be able to be referenced and called throughout the whole system whenever any authentication is needed as opposed to re writing the same logic.

# Detailed UML Design

## UML Class Diagram

Classes expected within this application:

- Menu

- MenuItem

- Basket

- Table

- CustomerSession

- BasketItem

- Order

- OrderItem

- Manager

- PaymentService

- POSService

![](images/stage-one/image8.png)

*Figure 6: Class Diagram*

> Mermaid source: [`diagrams/06-class-diagram.mmd`](diagrams/06-class-diagram.mmd)

The class diagram above Figure 6: Class Diagram identifies 11 classes as proposed above, each class shown within the diagram provides detail on all attributes and methods it contains illustrating its visibility using the +, -, \# notation where + indicates public, - indicates private and \# protected. The diagram also provides the relationships between each class for example; the basket class contains the basketItem which references a menuItem.

The diagram successfully demonstrates object-oriented principles such as encapsulation, for example, the basket class contains all the methods and attributes associated with the basket such as housing selected items and calculating the basket total while the basketItem class contains attributes and methods regarding the individual item itself such as its current and the provided method to update the quantity.

The diagram supports the projects functional requirements, for example, Table 3: Functional Requirements (ID11) requires the system to allow multiple quantities of the same item to be added to the basket while also allowing these quantities to be updated, this is correctly illustrated inside the basketItem class where an item has a set quantity attribute and a private method allowing this quantity to be updated.

## Sequence Diagrams

### QR Code Access and Basket Management

![](images/stage-one/image9.png)

*Figure 7: QR Code and Basket Sequence Diagram*

> Mermaid source: [`diagrams/07-sequence-qr-basket.mmd`](diagrams/07-sequence-qr-basket.mmd)

The above Figure 7: QR Code and Basket Sequence Diagram demonstrates the sequence of events as a customer scans the QR code to a customer selecting and adding an item to their basket, the diagram shows that the first interaction with the system is when the customer initially scans the tables QR code, once scanned the table is identified and the menu is displayed back to the user allowing them to select and add items to their basket subject to availability.

Within this diagram there is a logic box handling an if statement, this is to check whether the selected item is available, if they are the sequence continues to calculate the basket total and update the web interface for the user, if not the item addition is rejected and the web interface provides a message to alert the user that the item is unavailable and was unsuccessfully added to the basket.

### Checkout, Payment and POS system Integration

![](images/stage-one/image10.png)

*Figure 8: Checkout, Payment and POS System Integration Sequence Diagram*

> Mermaid source: [`diagrams/08-sequence-checkout-payment-pos.mmd`](diagrams/08-sequence-checkout-payment-pos.mmd)

The sequence diagram as seen above in Figure 8: Checkout, Payment and POS System Integration Sequence Diagram, provides the sequence of processes which occur when a customer attempts to checkout their basket and make a payment. It includes the integration and communication with the third-party payment service provider and the cafés current POS system.

As displayed in the diagram the sequence begins when a user interacts with the web interface and attempts to checkout, the process then hits a check to ensure the basket has at least one item before continuing, if a non-empty basket is present the web interface will present the user with an order confirmation prompt to provide a summary of order details and allow them to give any additional notes. Once a user proceeds with an order the diagram correctly demonstrates integration with the payment service provider, requesting to take payment and returning the status of payment, if payment fails the user is alerted and the sequence ends however if the payment succeeds the order is sent to the external POS system and order confirmation details are returned to the user via the web interface.

### Authentication and Admin Interface

![](images/stage-one/image11.png)

*Figure 9: Authentication and Admin Interface Sequence Diagram*

> Mermaid source: [`diagrams/09-sequence-auth-admin.mmd`](diagrams/09-sequence-auth-admin.mmd)

The Figure 9: Authentication and Admin Interface Sequence Diagram above shows the processes involved when a user attempts to access and interact with the admin processes. It outlines the presentation layer being the admin interface and demonstrates the processes within the business logic layer such as authentication, when a user attempts to access the admin interface, they must request authorisation, if successful the interface returns providing them with the ability to choose between one of the admin processes.

Once an authorised user selects a process the sequence demonstrates that the system authenticates them providing access to that internal process only if authorised, once authenticated the user can make changes to the menu via adding, deleting or disabling an item and once either of these actions are completed the menu is updated across the whole system.

The diagram identifies the confirmation process when an attempt to delete an item occurs, if the user selects an item to delete, they are met with a confirmation request which they can either confirm or cancel and only once confirmed will the item be successfully deleted from the menu.

# Data Design 

## Data Requirements

| **ID** | **Entity**      | **Purpose**                                                                                                                                                   | **Related Requirement** |
|--------|-----------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------|
| 1      | Menu            | Represents the digital menu and organises the available food, drink, etc                                                                                      | FR3, FR7, FR18          |
| 2      | MenuItem        | Represents the individual item within the digital menu, stores information such as name, desc, price and rating                                               | FR3–FR6                 |
| 3      | Table           | Represents the physical table in the café, contains the table reference to be used to identify table numbers                                                  | FR1, FR2                |
| 4      | CustomerSession | Represents the current interaction with the application per customer, ensures the table number, basket and order is saved without a customer needing to login | FR1–FR2, FR10–FR15      |
| 5      | Basket          | Represents the digital basket, stores each individual selected item and calculates the total order price                                                      | FR10–FR14               |
| 6      | BasketItem      | Represents the individual item within the basket, contains information on the item name, quantity and price                                                   | FR10–FR13               |
| 7      | Order           | Represents the customer order, contains all selected items, the total price, the table reference and any additional notes supplied by the user                | FR15–FR17, FR20         |
| 8      | OrderItem       | Represents the individual items associated with the order                                                                                                     | FR15, FR20              |
| 9      | Manager         | Represents the cafés authorised manager, ensures secure access to admin processes                                                                             | FR18–FR19, NFR7         |
| 10     | Payment         | Records payment details such as total amount, order reference and transaction status.                                                                         | FR17, NFR8–NFR9         |

*Table 8: Data Requirements*

The above Table 8: Data Requirements provides each entity, its purpose within the system and its relation to the functional and non-functional requirements, providing useful insight for the future design processes such as the creation of an entity relationship diagram as seen below in Figure 10: Entity Relationship Diagram.

## Entity Relationship Diagram

![](images/stage-one/image12.png)

*Figure 10: Entity Relationship Diagram*

> Mermaid source: [`diagrams/10-entity-relationship-diagram.mmd`](diagrams/10-entity-relationship-diagram.mmd)

The above Figure 10: Entity Relationship Diagram provides the relationships between each proposed entity within the system, it showcases what data will be stored against each individual entities including their primary keys, foreign keys and general data. It outlines the relationships demonstrating both one to one and one to many where appropriate.

As the diagram shows each entity relates to one or multiple others, for example, the menuItem shares a many to one relationship with the menu where one menu can reference one or more menuItems, it shows a one to many relationship with the orderItem where one menuItem can relate to one or many orderItems and a third one to many relationship with the basketItem providing a reference to how one menuItem can relate to one or many basketItems.

Using this diagram will help with the setup and maintenance of the intended relational database which will be implemented to support the storage and handling of data within the proposed software system.

## Data Dictionary 

| **ID** | **Entity**      | **Attribute**      | **Data Type** | **Description**                                       | **Constraint**                                     |
|--------|-----------------|--------------------|---------------|-------------------------------------------------------|----------------------------------------------------|
| 1      | Menu            | menu_id            | INT           | Unique identifier for each menu.                      | PK; NOT NULL                                       |
| 2      | Menu            | menu_name          | VARCHAR(100)  | Name of the café’s digital menu.                      | NOT NULL                                           |
| 3      | MenuItem        | item_id            | INT           | Unique identifier for each product.                   | PK; NOT NULL                                       |
| 4      | MenuItem        | menu_id            | INT           | Menu containing the product.                          | FK → Menu(menu_id); NOT NULL                       |
| 5      | MenuItem        | name               | VARCHAR(100)  | Product name.                                         | NOT NULL                                           |
| 6      | MenuItem        | description        | TEXT          | Description on product details page.                  | NOT NULL                                           |
| 7      | MenuItem        | price              | DECIMAL(10,2) | Current selling price.                                | NOT NULL; price \>= 0                              |
| 8      | MenuItem        | image_url          | VARCHAR(255)  | Location of product image.                            | NOT NULL                                           |
| 9      | MenuItem        | average_rating     | DECIMAL(2,1)  | Average customer rating (1–5 stars).                  | NULL allowed; 1 \<= rating \<= 5                   |
| 10     | MenuItem        | category           | VARCHAR(20)   | Food, drink or merchandise.                           | NOT NULL; Food / Drink / Merchandise               |
| 11     | MenuItem        | is_available       | BOOLEAN       | Indicates whether product can be ordered.             | NOT NULL; DEFAULT TRUE                             |
| 12     | CafeTable       | table_id           | INT           | Unique identifier for each café table.                | PK; NOT NULL                                       |
| 13     | CafeTable       | qr_reference       | VARCHAR(100)  | Unique QR reference used for table identification.    | UNIQUE; NOT NULL                                   |
| 14     | CustomerSession | session_id         | VARCHAR(100)  | Unique identifier for a customer session.             | PK; NOT NULL                                       |
| 15     | CustomerSession | table_id           | INT           | Table associated with the session.                    | FK → CafeTable(table_id); NOT NULL                 |
| 16     | CustomerSession | started_at         | DATETIME      | Time at which the session began.                      | NOT NULL                                           |
| 17     | Basket          | basket_id          | INT           | Unique identifier for a shopping basket.              | PK; NOT NULL                                       |
| 18     | Basket          | session_id         | VARCHAR(100)  | Customer session associated with basket.              | FK → CustomerSession(session_id); UNIQUE; NOT NULL |
| 19     | Basket          | total              | DECIMAL(10,2) | Overall basket value.                                 | NOT NULL; DEFAULT 0.00; total \>= 0                |
| 20     | BasketItem      | basket_item_id     | INT           | Unique identifier for a basket entry.                 | PK; NOT NULL                                       |
| 21     | BasketItem      | basket_id          | INT           | Basket containing this entry.                         | FK → Basket(basket_id); NOT NULL                   |
| 22     | BasketItem      | item_id            | INT           | Selected menu product.                                | FK → MenuItem(item_id); NOT NULL                   |
| 23     | BasketItem      | quantity           | INT           | Number of units selected.                             | NOT NULL; quantity \> 0                            |
| 24     | BasketItem      | unit_price         | DECIMAL(10,2) | Unit price used for subtotal.                         | NOT NULL; unit_price \>= 0                         |
| 25     | CustomerOrder   | order_id           | INT           | Unique identifier for a submitted order.              | PK; NOT NULL                                       |
| 26     | CustomerOrder   | session_id         | VARCHAR(100)  | Session that originated the order.                    | FK → CustomerSession(session_id); NOT NULL         |
| 27     | CustomerOrder   | table_id           | INT           | Café table associated with order.                     | FK → CafeTable(table_id); NOT NULL                 |
| 28     | CustomerOrder   | total              | DECIMAL(10,2) | Final monetary value of the order.                    | NOT NULL; total \>= 0                              |
| 29     | CustomerOrder   | notes              | TEXT          | Optional special requests, dietary or allergen notes. | NULL allowed                                       |
| 30     | CustomerOrder   | payment_status     | VARCHAR(20)   | Current payment state of order.                       | NOT NULL; allowed values TBD                       |
| 31     | CustomerOrder   | created_at         | DATETIME      | Time at which order was created.                      | NOT NULL                                           |
| 32     | OrderItem       | order_item_id      | INT           | Unique identifier for an order entry.                 | PK; NOT NULL                                       |
| 33     | OrderItem       | order_id           | INT           | Order containing product.                             | FK → CustomerOrder(order_id); NOT NULL             |
| 34     | OrderItem       | item_id            | INT           | Menu product purchased.                               | FK → MenuItem(item_id); NOT NULL                   |
| 35     | OrderItem       | quantity           | INT           | Quantity in the order.                                | NOT NULL; quantity \> 0                            |
| 36     | OrderItem       | unit_price         | DECIMAL(10,2) | Unit price captured at ordering time.                 | NOT NULL; unit_price \>= 0                         |
| 37     | Manager         | manager_id         | INT           | Unique identifier for administrative user.            | PK; NOT NULL                                       |
| 38     | Manager         | username           | VARCHAR(100)  | Manager login identifier.                             | UNIQUE; NOT NULL                                   |
| 39     | Manager         | credential_hash    | VARCHAR(255)  | Securely stored credential representation.            | NOT NULL; no plaintext passwords                   |
| 40     | Manager         | role               | VARCHAR(50)   | Role determining administrative permissions.          | NOT NULL                                           |
| 41     | Payment         | payment_id         | INT           | Unique identifier for payment record.                 | PK; NOT NULL                                       |
| 42     | Payment         | order_id           | INT           | Order associated with payment.                        | FK → CustomerOrder(order_id); NOT NULL             |
| 43     | Payment         | amount             | DECIMAL(10,2) | Amount submitted for payment.                         | NOT NULL; amount \>= 0                             |
| 44     | Payment         | status             | VARCHAR(20)   | Current payment transaction outcome.                  | NOT NULL; allowed values TBD                       |
| 45     | Payment         | provider_reference | VARCHAR(255)  | Reference returned by provider, if supplied.          | NULL allowed                                       |
| 46     | Payment         | created_at         | DATETIME      | Time payment record was created.                      | NOT NULL                                           |

*Table 9: Data Dictionary*

The above Table 9: Data Dictionary correctly defines the main entities, attributes, data types, descriptions and constraints for all the entities proposed within the class and entity relationship diagrams.

# User Interface Design

The full user interface design is in [`ui-design.md`](ui-design.md), with the screen navigation flow in [`diagrams/12-screen-flow.mmd`](diagrams/12-screen-flow.mmd). In summary:

- **Mobile-first** (client Q15, NFR6, NFR10): designed at phone width with a sticky bottom basket bar; 2-column grid on tablets (600–1024 px) and 3–4 columns with a basket side panel on desktop (> 1024 px).
- **Customer screens:** QR landing, menu (category chips, search, popular items), item detail, basket, checkout (name, email, optional phone, allergen notes) and confirmation (payment/POS status, retry after decline, rate your items). Payment uses Stripe's hosted page, so no card details are entered in the app (NFR8).
- **Admin screens:** login, item list with availability toggles, add/edit form, delete confirmation dialog (FR19) and an optional "orders needing attention" page.
- **Unavailable items** (client Q5, FR6) stay visible with a text "Unavailable" badge and icon, a greyed image and no Add button, so the status never relies on colour alone.
- Every screen lists its loading, empty and error states (invalid QR, expired session, no search results, declined or pending payment, POS delay, login lockout).
- An **accessibility checklist** targets WCAG 2.2 AA: contrast, 44 px tap targets, labelled inputs and a logical focus order.
- Branding is a placeholder palette held in CSS variables until the café supplies assets.

# AI-Assisted Software Engineering Process

| **ID** | **AI Tool Used** | **Reason**                                                                                                                          | **Result**                                                                     |
|--------|------------------|-------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------|
| 1      | ChatGPT          | Using the project overview AI was used to generate questions for the client to ensure all requirements were gathered and understood | Client requirement questions                                                   |
| 2      | ChatGPT          | To generate the functional and non-functional requirements needed for the completion of the project                                 | Functional and non-functional requirements                                     |
| 3      | ChatGPT          | To generate the use case table                                                                                                      | Use cases                                                                      |
| 4      | ChatGPT          | To generate, analyse and validate the system context diagram                                                                        | A system context diagram                                                       |
| 5      | ChatGPT          | To generate and validate the use case diagram                                                                                       | Use case diagram                                                               |
| 6      | ChatGPT          | To generate the activity diagrams for the two main workflows                                                                        | Produced the activity diagram for both the admin and main application workflow |
| 7      | ChatGPT          | To generate the system class diagrams                                                                                               | Produced 11 classes and their relationships                                    |
| 8      | ChatGPT          | To generate the sequence diagrams                                                                                                   | Produced the three sequence diagrams                                           |
| 9      | ChatGPT          | Generate the entity relationship diagram                                                                                            | Created an ERD                                                                 |
| 10     | ChatGPT          | Create the table containing the data dictionary                                                                                     | Created a data dictionary table                                                |
| 11     | ChatGPT          | To generate the data dictionary table and all data within                                                                           | Produced an accurate data dictionary table                                     |

*Table 10: AI Tools used throughout Design Process*

AI tools have been used throughout the lifecycle of this projects design, all outputs generated have been critically evaluated and processed to ensure that it is relevant, valid and understood. The above Table 10: AI Tools used throughout Design Process outlines the AI tool used, how it was used to assist in the design and the produced result.

## AI Prompts

- Prompt used in the generation of the requirement client questions:

> “Consider that you are a master software engineer consultant, you have been given this task to create a web app to allow customers within a cafe to browse and order food directly from their tables rather than going up to the till. provided below is the current project description:
>
> **\<\< SECTION 2 PASTED \>\>**
>
> Ensuring you remain within scope, can you generate a set of questions which I can take to the client to fill any gaps in knowledge surrounding the requirement. provide this as a simple bullet point list without the extra fluff or explanations, just one bullet pointed question after another.”

- Prompt used to generate functional requirements, non-functional requirements and their priority using the MoSCoW prioritisation method:

> “You are a software requirements engineer, using the provided project overview, find, evaluate and produce all functional and non-functional requirements necessary for the efficient completion of this application, provide the level of priority for each requirement using the MoSCoW prioritisation method”

- Prompt used to generate the use cases for each interaction between the user and the system:

“Create a text-based use case specifications in the form of a table for all the expected interactions within the system based on the validated requirements below:

**\<\< VALIDATED REQUIREMENTS \>\>**  
  
The table headers are:

**ID**

**Name**

**Actor**

**Goal**

**Preconditions**

**Trigger**

**Success Scenario**

Return the result in a formatted table which can be used within the design specifications word document”

- Prompt used to create the system context diagram:

“Create a system context diagram for the following approved requirements:

\<\< REQUIREMENTS \>\>

Identify:  
- The system boundary  
- External users/actors  
- External systems  
- Information exchanged across each boundary

Return Mermaid code only. Do not invent external systems or actors. If an element is  
uncertain, mark it as TBD rather than inventing it.”

Once this prompt had run, the following prompt was used to validate the diagrams created against the requirements:

“Review this proposed requirements diagram against the approved requirements.

\[INSERT DIAGRAM OR MERMAID CODE\]  
\[INSERT APPROVED REQUIREMENTS\]

Identify:  
1. Missing actors or processes  
2. Elements that are unsupported by the requirements  
3. Incorrect relationships  
4. Incorrect system boundaries  
5. Ambiguous elements

Do not redesign the diagram unless asked. Explain each issue so the requirements engineer can  
correct it.”

- Prompt used to generate the UML use case diagram:

“Generate a UML use case diagram from these requirements:

\<\< REQUIREMENTS \>\>

Show system boundary, actors, major use cases, actor associations, and only justified \<\> (mandatory reuse) and \<\> (conditional behaviour) relationships.”

Once this prompt had run, the following prompt was used to validate the diagrams created against the requirements:

“Review this proposed requirements diagram against the approved requirements.

\[INSERT DIAGRAM OR MERMAID CODE\]  
\[INSERT APPROVED REQUIREMENTS\]

Identify:  
1. Missing actors or processes  
2. Elements that are unsupported by the requirements  
3. Incorrect relationships  
4. Incorrect system boundaries  
5. Ambiguous elements

Do not redesign the diagram unless asked. Explain each issue so the requirements engineer can  
correct it.”

- Prompt used to generate both the main application workflow and the admin workflow activity diagram:

“Generate a UML Activity Diagram based on the provided requirements. The workflow may involve interactions between a user, an application, and external services.

The diagram must include:

- An initial node indicating the start of the process.

- All major activities performed throughout the workflow.

- Decision nodes with clearly labeled conditions.

- Alternative paths representing different outcomes or exceptions.

- Relevant conditions on each branching path.

- A final node indicating the end of the process.

- Swimlanes, where applicable, to separate responsibilities among the User, Application, and External Services.

The requirements are as follows:

\<\< REQUIREMENTS \>\>

Ensure the workflow is complete, logically ordered, and represents both normal and exceptional execution paths. Use standard UML Activity Diagram notation and clearly label all activities, decisions, conditions, and swimlanes.”

The diagram was then validated against the requirements and analysed to reduce inaccuracies using this prompt:

“Review this proposed requirements diagram against the approved requirements.

\<\< DIAGRAM \>\>

\<\< REQUIREMENTS \>\>

Identify:

1.  Missing activities

2.  Unsupported elements by the requirements

3.  Incorrect activity flows

4.  Incorrect swimlane responsibilities

5.  Ambiguous decision points

> Do not redesign the diagram unless asked. Explain each issue so the requirements engineer can correct it.”

- The prompt used to create the software architecture diagram:

“Generate a software architecture diagram tailored to my project as specified below:

Project overview: \<\< PROJECT OVERVIEW \>\>

requirements: \<\< REQUIREMENTS \>\>

architecture style: client-server architecture

Follow this template:

User

\|

v

Presentation Layer

\|

v

Application / Business Logic Layer

\|

+---- Authentication Service

\|

+---- Project Management Service

\|

+---- Reporting Service

\|

v

Data Access Layer

\|

v

Database

The diagram should show the main components or layers and their relationships. Include external services, such as an AI API, payment gateway, email service, or third-party data source, if applicable.”

- Prompt used to generate the system class diagram:

> “Given a list of classes:
>
> \<\< CLASSES \>\>
>
> Create a UML Class Diagram for my system, including class names, attributes, methods, visibility (+, -, \#, \\), associations, multiplicity, inheritance, aggregation, and composition where appropriate.
>
> Explain each class’s purpose, justify relationships, and demonstrate how the diagram aligns with the system’s architecture and functional requirements.
>
> Use standard UML notation.”

- Prompt used to generate the sequence diagrams:

“Develop Sequence Diagrams for important system interactions given below:

\<\< SYSTEM INTERACTIONS \>\>

At least two significant scenarios should be modelled, unless the project is exceptionally small.

Each Sequence Diagram should show:

• Actors and participating objects.

• Lifelines.

• Messages.

• The order of interactions.

• Return messages, where useful.

• Alternative or exceptional paths.

• Relevant activation bars.

Explain the sequence of interactions and how the system handles invalid credentials or other

relevant errors.

The sequence diagrams must be consistent with the class and architecture diagrams as provided below:

\<\< CLASS AND ARCHITECTURE DIAGRAMS \>\>”

- Prompt used to generate the Entity Relationship Diagram (ERD):

“Using the proposed entities:

\<\< ENTITIES \>\>

Generate an Entity Relationship Diagram (ERD). The ERD should include:

• Entities.

• Attributes.

• Primary keys.

• Foreign keys.

• Relationships.

• Cardinality.

• Relevant constraints.”

- Prompt used to generate the data dictionary table:

> “generate a table which can be used as a data dictionary for the main entities.
>
> these are the headers which the table must have:
>
> Entity
>
> Attribute
>
> Data
>
> Type
>
> Description
>
> Constraint
>
> The data dictionary should be consistent with the class diagram and database model.”

## Evaluation of AI Outputs

### Requirement client questions

Given the prompt the AI agent generated a concise list of 70 plus questions. Each question has been reviewed against set criteria, such as; is the question relevant? Does the question answer any outstanding confusion? Has the question already been asked? Can the question be condensed into another? Following these criteria a total of 15 questions were used; some were modified and or combined but most were cut as their answers would have provided no real value due to it already being known.

### Functional and Non-Functional Requirements

The provided prompt generated a large and detailed list of functional and non-functional requirements, provided their priority status as expected and gave solid reasons and evaluations for each requirements need. Although all requirements generated were useful not all of them were in scope and needed for this system, after reviewing each of them based on their relevance, whether they are within this projects scope or simply whether they are correct, a list for both functional and non-function has been made.

### Use Cases

After being supplied with the prompt, the AI agent successfully generated a table providing all the use cases, the results from the prompt were highly accurate and after careful evaluation, most were kept and inputted within this document, there were some which were unnecessary and therefore skipped.

### System Context Diagram

The diagram generated with AI initially was largely consistent with the provided requirements, successfully identifying the system boundary, the external services which will be interacted with and the external actors. It successfully illustrated each internal and external process between the different actors and external services. Due to a lack of clarity regarding some of the requirements some processes were assumed and not supported via the given requirements or missing entirely such as the restriction of checking out an empty basket and preventing users from adding unavailable items to the basket. After adding clarification and correcting assumptions the diagram was regenerated which provided an overall better result ensuring accurate depictions of internal and external processes and mitigating any potential hallucinated processes made based on false assumptions.

### Use Case Diagram

Using AI to generate the use case diagram produced a strong initial result which aligned with the provided requirements, it successfully outlined the system boundary and identified the external actors interacting with the system processes. After validation and analysing the diagram, multiple revisions were made to ensure a more accurate overall implementation, some of these revisions include the removal of use cases which were related to requirements that were not deemed a must priority, the addition of more accurate information regarding basket logic and updating incorrect relationships. One major inaccuracy was the diagram proposed that the basket totals were only updated when the user entered its interface, this does not align with the requirement Table 3: Functional Requirements ID13 that the basket must update totals automatically. From this the diagram was updated to show the relationship between an item being added, updated or removed from the basket and the baskets total being updated.

Another update made was to better align with the non-functional requirement Table 4: Non-Functional Requirements ID7 which states only authorised users can access admin processes, initially the proposed design simply stated that authentication was needed when the café manager accessed the admin interface but did not illustrate any authentication process between admin processes and attempts to access them. The updated design now includes the appropriate relationships demonstrating that authentication must happen before access is granted.

### Activity Diagram

Both activity diagrams generated with the prompt provided an accurate depiction of both the main application and the admin workflows, after passing the initial diagrams through validation using the prompt given in the above section AI Prompts some important mistakes were highlighted, one of these mistakes was incorrect handling of empty baskets during checkout, before validation the diagram proposed that a user could checkout regardless of whether their item was empty, the updated diagram correctly illustrates an appropriate check to prevent a user from doing this.

### System Class Diagrams

The system class diagram generated by the AI agent had no major issues after evaluation and validation, it successfully outlines the 11 classes provided showing all methods and attributes within, it highlights relationships between the different classes and correctly chose and provides illustration for the privacy following the provided notation. A decision the AI made was to not include inheritance as there are no cases where it is applicable, the menuItem does not break down into separate food, drink, etc classes and there is no use for a user super class as customers do not hold personal accounts therefore the only user within the system is the manager, after evaluation this decision has been agreed with and no updates were made to the original diagram.

### Sequence Diagrams

The prompt generated three sequence diagrams providing correct illustration for the processes involved with each interaction provided, it correctly identified the actors, lifelines and order of events including alternate paths when different edge cases are met and providing illustration on messages provided to users. One problem was identified within the authentication diagram Figure 9: Authentication and Admin Interface Sequence Diagram, it identified the process of deleting a menu item and successfully illustrated an item being removed from the menu however it skipped the process of user confirmation before deletion, after analysing the diagram the AI agent was prompted to re-generate the design to include confirmation from the user through the interface to ensure accidental deletions are minimised as much as possible.

### Entity Relationship Diagram (ERD)

After prompting the AI agent to generate an ERD based on the given validated entities it successfully created a diagram consistent with the requirements and rules supplied. The AI correctly found and illustrated the entities including all primary and foreign keys, other contained data and the relationships between each entity.

Ultimately all key data including keys and the provided relationships were correct and therefore no modifications were needed however from a visual standpoint the diagram was created with a lack of visual appeal, there was an error regarding the contrast of text against the chosen background where each entity field was given a light purple background and utilised white as its font colour, this meant that the text was unreadable. From this error the AI was re-prompted and asked to update the diagram from a design standpoint alone ensuring better colours were used to provide better contrast.

## Human Decision Making

Throughout the design of the proposed software AI has been used to assist in the investigation and evaluation of core decisions including the generation of diagrams and tables, however as AI is just an assistant within this project some decisions have been made without its help. An example of this includes the creation of the data requirements table which is used to identify each data entity within the application, their purpose and how they relate to the requirements outlined at the beginning of the report.

Another example of this is from the sequence diagrams, the initial response from AI was from a broad viewpoint correct however it identified to be missing some key processes such as a lack of confirmation during the menu item delete process within the admin and authentication flow, after this issue was identified the diagram was correctly updated to add an additional layer to the logic querying the user before deleting an item to ensure the action was intentional and to alert them that the action is permanent.

# Design Valuation and Critical Evaluation

## Design Review with the Project Owner

| **ID** | **Question**                                                                                                                                                                  | **Client Answer**                                                                                                                                     | **Updates Made** |
|--------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------|------------------|
| 1      | Does the proposed web ordering system meet your original expectations and address the main problems you wanted to solve?                                                      | “yeah it meets my expectations perfectly and allows me to fire unneeded staff members to save on costs”                                               | None             |
| 2      | Does the proposed QR code ordering process provide a simple and convenient way for customers to browse the menu, manage their basket and place orders?                        | “Absolutely it does allow the, th \*lips smack\* the people to do that, it perfectly allows them to browse the menu and I don’t have to look at them” | None             |
| 3      | Does the proposed design include all the essential features you expected, or is there any functionality you believe is missing?                                               | “all the feature that I expected are there, there is nothing missing, it is a work of art and perfect”                                                | None             |
| 4      | Are you satisfied with how the proposed system will integrate with your existing POS system and a secure online payment provider?                                             | “yes sir you have satisfied me”                                                                                                                       | None             |
| 5      | Does the proposed administrative interface provide the menu management functionality you require, and do you believe the overall design will support the café's future needs? | “it will support my future needs with firing staff with software and save me money, so its great”                                                     | None             |

*Table 11: Client Validation Questions*

To validate that the design accurately aligned with the project’s needs and requirements, questions were asked, the above Table 11: Client Validation Questions provides the list of questions asked to the client to ensure the requirements and design has met their expectations. The questions were proposed to the client in person, and all recorded responses are a direct quote of the clients answer.

From this no changes were made and the design was deemed successful in the eyes of the client allowing us to move on with the next stage of the application.

# Conclusion and Readiness for Implementation

To conclude this document provides an accurate proposal for the design of the requested software, it has successfully narrowed the scope, gained insight from the client to generate appropriate and important requirements and has strongly documented diagrams to assist in the development stages. The diagrams and tables throughout have identified key features and accurately represent and provide results regarding the proposed requirements, for example the class diagram Figure 6: Class Diagram aligns with the proposed requirement Table 3: Functional Requirements (ID11) which requires the system to allow multiple quantities of the same item to be added to the basket and allows this quantity to be updated once added.

Another example is within Figure 4: Activity Diagram for Admin Workflow, It aligns with the non-functional requirement outlined within Table 4: Non-Functional Requirements (ID7) showing that only authorised users will be allowed access to the internal admin functions and provides correct workflows for the addition, removal and temporary disabling of menu items.

Although the design is mostly competed and provides an excellent guide to follow during the development and implementation stage, there are still key elements missing. One of these elements includes the user interface design, this section was ultimately not completed due to a lack of time and although the underlying backend business and data layers can be completed the presentation layer will need to be postponed until this design stage has been completed.

# References

Wikipedia, 2026. *MoSCoW Method.* \[Online\]  
Available at: https://en.wikipedia.org/wiki/MoSCoW_method  
\[Accessed 9 November 2026\].

# Appendix

## Appendix A

Completed within AI-Assisted Software Engineering Process
