# Requirements (build reference)

Condensed from `stage-one-design-spec.md` for implementation sessions. **Read this instead of the full spec.** It has every FR, NFR, UC, the client's answers and the data dictionary. Diagrams are in `diagrams/*.mmd`. Decisions recorded in `BUILD_PLAN.md` → Open questions override anything here.

## Client clarification answers

| **ID** | **Question** | **Client Answer** |
| --- | --- | --- |
| 1 | Which customer details are mandatory during the checkout process? | Their name and email are required; their phone number is optional |
| 2 | Will customers need to provide their table number manually, or will each table's QR code automatically identify their location? | The tables QR code will provide the table number for the user. |
| 3 | What categories should be available within the menu? | Breakfast, Lunch, Light bites, Drinks, Cakes and Pastries and Café Merchandise |
| 4 | What information should be displayed when a customer selects a specific menu item? | An image of the item, its name, a concise description, its price and its average rating in the form of a 1 – 5-star rating illustration. |
| 5 | Should unavailable menu items remain visible on the menu, or should they be hidden? | Items should remain visible but provide a strong identifier that it is currently unavailable to prevent customer confusion. |
| 6 | Should a user be able to input multiple instances of the same item into their basket and should they be able to update the count once added? | Yes, the customer should be able to add multiple instances and update that number once added. |
| 7 | Should customers be able to add special instructions or dietary requests to individual items? | Customers should be provided with a notes text area during the checkout period with a statement indicating to add any food update such as allergens etc. |
| 8 | Which payment methods should the application support? | The app should support regular credit/debit card, PayPal, apple pay and google pay. If users want to pay cash, they must order at the till. |
| 9 | How should customers receive confirmation of their order? | A Confirmation screen should appear providing their order number and total price and they should be sent a confirmation email including a digital receipt. |
| 10 | Will the café manager require a password-protected administrative interface? | Yes, there must be security to prevent non authorised people from accessing the admin page. |
| 11 | Should the café manager be able to temporarily disable menu items without deleting them? | Yes, items should be able to be disabled and hidden from users without being deleted. |
| 12 | Are there any existing systems within the café that the application needs to integrate with? | Yes, the app must integrate with our current POS system to accept, display and allow updates to the customer orders. |
| 13 | Approximately how many customers are expected to use the application simultaneously during peak service hours? | During peak service hours it is expected that there can be up to 50 customers attempting to use the system at the same time. |
| 14 | What should happen if the customer closes or loses connection to the app while making an order? | The app should save a user’s progress, ensuring that when connection is regained, they have not lost any progress with their order. |
| 15 | What devices are customers most likely to use when accessing the application? | In most cases customers will be using their mobile phones to access the application. |

## User needs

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

## Functional requirements

| **FR** | **Functional Requirement** | **Priority** |
| --- | --- | --- |
| 1 | The system shall allow customers to access the web application by scanning a QR code displayed on their table. | Must |
| 2 | Each QR code should provide a reference which the system uses to automatically detect the user’s table. | Must |
| 3 | The system shall display a digital menu containing the café's available food, drink and merchandise products. | Must |
| 4 | The system shall allow customers to select individual menu items to view additional information. | Must |
| 5 | Each menu item's detail page shall display its name, image, concise description, price and average customer rating using a 1–5-star illustration. | Must |
| 6 | The system shall identify items that are temporarily unavailable and prevent customers from adding them to their baskets. | Must |
| 7 | The system shall allow customers to search menu items by their names or relevant keywords. | Must |
| 8 | The system should provide an appropriate message when a search or filter produces no matching results. | Should |
| 9 | The system could display recommended or popular menu items to help customers discover products. | Could |
| 10 | The system shall allow customers to add and remove menu items to a shopping basket. | Must |
| 11 | The system shall allow customers to add multiple quantities of the same menu item to the basket and update the quantity after being added. | Must |
| 12 | The system shall display the item name, unit price, quantity and subtotal for each basket entry. | Must |
| 13 | The system shall automatically calculate and update the total cost of the basket whenever its contents change. | Must |
| 14 | The system shall prevent customers from checking out with an empty basket. | Must |
| 15 | The system shall provide a checkout page where customers can review their selected products and final order total. | Must |
| 16 | The system shall provide a notes text area where customers can enter special requests, dietary requirements or allergen-related information. | Must |
| 17 | The system shall both allow support payment using credit/debit cards and integrate with a secure online payment provider to process customer transactions. | Must |
| 18 | The system shall provide a separate, protected administrative interface for the café manager where they can add, remove and disable menu items. | Must |
| 19 | The system should request confirmation before permanently deleting menu items. | Should |
| 20 | The system shall integrate with Alfie’s Café's existing POS system and should automatically send paid orders to the POS for processing. | Must |

## Non-functional requirements

| **NFR** | **Non-Functional Requirement** | **Priority** |
| --- | --- | --- |
| 1 | The application shall support a minimum of 50 simultaneous active customer sessions without system failure or significant service degradation. | Must |
| 2 | The system shall remain responsive and preserve correct order data when 50 customers simultaneously browse, modify baskets or submit orders. | Must |
| 3 | The menu should load within 3 seconds of the user scanning the QR code under normal mobile-network test conditions. | Should |
| 4 | Selected items should be added to the basket within 1 second for at least 95% of user interactions. | Should |
| 5 | The application shall provide a clear, consistent and easy-to-navigate interface that allows first-time customers to place an order without prior training. | Must |
| 6 | The user interface shall be optimised primarily for smartphone use and shall provide consistent navigation between the menu, item details, basket and checkout screens. | Must |
| 7 | The application shall restrict access to the administrative interface to authenticated, authorised users. | Must |
| 8 | The application shall use a payment integration that meets the applicable PCI DSS requirements and shall not unnecessarily store or process raw payment card details. | Must |
| 9 | The application shall maintain the integrity of basket, order and payment records during recoverable system errors and temporary network failures. | Must |
| 10 | The application shall use a responsive layout that adapts to commonly used smartphone, tablet and desktop screen sizes. | Must |
| 11 | The application shall support current stable versions of major browsers, including Google Chrome, Safari, Microsoft Edge and Firefox, where the required features are available. | Must |
| 12 | The application shall handle personal information in accordance with applicable UK data protection legislation, including UK GDPR and the Data Protection Act 2018 as amended. | Must |

## Use cases

| **ID** | **Name** | **Actor** | **Goal** | **Preconditions** | **Trigger** | **Success Scenario** |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Access Application via QR Code | Customer | Access the ordering application from a table. | Smartphone with QR scanning; valid table QR code. | Customer scans the table QR code. | 1\. Customer scans QR code. 2. Browser opens the application. 3. Digital menu appears. |
| 2 | Automatically Identify Customer Table | Customer | Associate an ordering session with the correct table. | Customer has scanned a valid table QR code. | Application receives the QR table reference. | 1\. System reads the reference. 2. Identifies the table. 3. Associates it with the ordering session. |
| 3 | View Menu Item Details | Customer | View product information before purchasing. | Digital menu is displayed. | Customer selects a menu item. | 1\. System retrieves item details. 2. Shows name, image, description, price and average 1–5-star rating. |
| 4 | View Unavailable Menu Items | Customer | Know which items cannot be ordered. | An item is marked unavailable. | Customer views or tries to add the item. | 1\. System checks availability. 2. Labels item unavailable. 3. Prevents adding it to basket. |
| 5 | Search Menu Items | Customer | Find products by name or keyword. | Digital menu is accessible. | Customer enters a search term. | 1\. System searches the catalogue. 2. Displays matching items. 3. Customer may select a result. |
| 6 | Add Item to Basket | Customer | Add an available item to the basket. | Customer has selected an available item. | Customer selects Add to Basket. | 1\. System checks availability. 2. Adds item. 3. Updates basket contents and total. |
| 7 | Remove Item from Basket | Customer | Remove an unwanted basket item. | Basket contains at least one item. | Customer selects Remove. | 1\. System identifies item. 2. Removes it. 3. Recalculates the total and displays basket. |
| 8 | Update Item Quantity | Customer | Adjust the quantity of a selected product. | Selected product is in basket. | Customer changes its quantity. | 1\. System updates quantity. 2. Recalculates item subtotal. 3. Recalculates basket total. |
| 9 | Review Order at Checkout | Customer | Check items and total before payment. | Basket contains at least one item. | Customer selects Checkout. | 1\. System opens checkout. 2. Displays selected items, quantities, prices and final total. |
| 10 | Pay for Order | Customer | Pay securely with a credit/debit card. | Customer has reached checkout; mandatory customer information TBD within validated list. | Customer initiates card payment. | 1\. System initiates secure provider payment. 2. Customer supplies card details. 3. Provider authorizes payment. 4. System records success. |
| 11 | Access Administrative Interface | Café Manager | Securely access menu administration. | Manager possesses authorized credentials. | Manager opens admin interface. | 1\. System requests authentication. 2. Manager enters credentials. 3. System verifies authorization and grants access. |
| 12 | Add Menu Item | Café Manager | Add a new product to the menu. | Manager is authenticated. | Manager selects Add Menu Item. | 1\. System opens creation form. 2. Manager enters product details. 3. System saves item according to availability settings. |
| 13 | Delete Menu Item | Café Manager | Remove a product from the active menu. | Manager authenticated; item exists. | Manager selects Delete. | 1\. Manager selects item. 2. System requests confirmation if implemented. 3. System deletes item from active menu. |
| 14 | Disable Menu Item | Café Manager | Make an item temporarily unorderable. | Manager authenticated; item exists. | Manager chooses Disable. | 1\. System changes availability status. 2. Customers cannot add item to basket. |
| 15 | View Customer Orders in POS | Café Employee | See received orders and associated table numbers. | Paid order successfully transferred to POS. | Employee opens POS order interface. | 1\. POS displays orders. 2. Employee selects one. 3. Views order details and table number. |

## Component responsibilities

| **ID** | **Component** | **Responsibility** | **Inputs** | **Outputs** |
| --- | --- | --- | --- | --- |
| 1 | QR Code & Table Identification | Automatically identifies the customer's table using the reference provided by the scanned QR code. | QR code table reference | Table number associated with the provided reference |
| 2 | Menu Management Service | Retrieves and displays menu items and their details, supports search functionality, and manages item availability. Allows authorised managers to add, remove and disable menu items. | Menu requests, search keywords, item selections and authorised administrative changes. | Menu item details, search results and updates to items |
| 3 | Basket & Checkout Service | Manages basket, calculates total, prevents disabled items from being added | Selected items, quantities, any changes to basket, checkout requests | Updated basket contents, calculated totals, and order summary |
| 4 | Order Management Service | Coordinates card payments through the external payment provider and submit successfully paid orders to the existing café POS system. | Confirmed checkout details, order total, table reference, customer notes and payment status | Payment requests, payment results, order records and paid orders submitted to the POS system |
| 5 | Authentication & Authorisation Service | Authenticates café managers and restricts access to the admin interface | Manager authentication information | Authentication results and access permissions |

## Data dictionary

| **ID** | **Entity** | **Attribute** | **Data Type** | **Description** | **Constraint** |
| --- | --- | --- | --- | --- | --- |
| 1 | Menu | menu_id | INT | Unique identifier for each menu. | PK; NOT NULL |
| 2 | Menu | menu_name | VARCHAR(100) | Name of the café’s digital menu. | NOT NULL |
| 3 | MenuItem | item_id | INT | Unique identifier for each product. | PK; NOT NULL |
| 4 | MenuItem | menu_id | INT | Menu containing the product. | FK → Menu(menu_id); NOT NULL |
| 5 | MenuItem | name | VARCHAR(100) | Product name. | NOT NULL |
| 6 | MenuItem | description | TEXT | Description on product details page. | NOT NULL |
| 7 | MenuItem | price | DECIMAL(10,2) | Current selling price. | NOT NULL; price \>= 0 |
| 8 | MenuItem | image_url | VARCHAR(255) | Location of product image. | NOT NULL |
| 9 | MenuItem | average_rating | DECIMAL(2,1) | Average customer rating (1–5 stars). | NULL allowed; 1 \<= rating \<= 5 |
| 10 | MenuItem | category | VARCHAR(20) | Food, drink or merchandise. | NOT NULL; Food / Drink / Merchandise |
| 11 | MenuItem | is_available | BOOLEAN | Indicates whether product can be ordered. | NOT NULL; DEFAULT TRUE |
| 12 | CafeTable | table_id | INT | Unique identifier for each café table. | PK; NOT NULL |
| 13 | CafeTable | qr_reference | VARCHAR(100) | Unique QR reference used for table identification. | UNIQUE; NOT NULL |
| 14 | CustomerSession | session_id | VARCHAR(100) | Unique identifier for a customer session. | PK; NOT NULL |
| 15 | CustomerSession | table_id | INT | Table associated with the session. | FK → CafeTable(table_id); NOT NULL |
| 16 | CustomerSession | started_at | DATETIME | Time at which the session began. | NOT NULL |
| 17 | Basket | basket_id | INT | Unique identifier for a shopping basket. | PK; NOT NULL |
| 18 | Basket | session_id | VARCHAR(100) | Customer session associated with basket. | FK → CustomerSession(session_id); UNIQUE; NOT NULL |
| 19 | Basket | total | DECIMAL(10,2) | Overall basket value. | NOT NULL; DEFAULT 0.00; total \>= 0 |
| 20 | BasketItem | basket_item_id | INT | Unique identifier for a basket entry. | PK; NOT NULL |
| 21 | BasketItem | basket_id | INT | Basket containing this entry. | FK → Basket(basket_id); NOT NULL |
| 22 | BasketItem | item_id | INT | Selected menu product. | FK → MenuItem(item_id); NOT NULL |
| 23 | BasketItem | quantity | INT | Number of units selected. | NOT NULL; quantity \> 0 |
| 24 | BasketItem | unit_price | DECIMAL(10,2) | Unit price used for subtotal. | NOT NULL; unit_price \>= 0 |
| 25 | CustomerOrder | order_id | INT | Unique identifier for a submitted order. | PK; NOT NULL |
| 26 | CustomerOrder | session_id | VARCHAR(100) | Session that originated the order. | FK → CustomerSession(session_id); NOT NULL |
| 27 | CustomerOrder | table_id | INT | Café table associated with order. | FK → CafeTable(table_id); NOT NULL |
| 28 | CustomerOrder | total | DECIMAL(10,2) | Final monetary value of the order. | NOT NULL; total \>= 0 |
| 29 | CustomerOrder | notes | TEXT | Optional special requests, dietary or allergen notes. | NULL allowed |
| 30 | CustomerOrder | payment_status | VARCHAR(20) | Current payment state of order. | NOT NULL; allowed values TBD |
| 31 | CustomerOrder | created_at | DATETIME | Time at which order was created. | NOT NULL |
| 32 | OrderItem | order_item_id | INT | Unique identifier for an order entry. | PK; NOT NULL |
| 33 | OrderItem | order_id | INT | Order containing product. | FK → CustomerOrder(order_id); NOT NULL |
| 34 | OrderItem | item_id | INT | Menu product purchased. | FK → MenuItem(item_id); NOT NULL |
| 35 | OrderItem | quantity | INT | Quantity in the order. | NOT NULL; quantity \> 0 |
| 36 | OrderItem | unit_price | DECIMAL(10,2) | Unit price captured at ordering time. | NOT NULL; unit_price \>= 0 |
| 37 | Manager | manager_id | INT | Unique identifier for administrative user. | PK; NOT NULL |
| 38 | Manager | username | VARCHAR(100) | Manager login identifier. | UNIQUE; NOT NULL |
| 39 | Manager | credential_hash | VARCHAR(255) | Securely stored credential representation. | NOT NULL; no plaintext passwords |
| 40 | Manager | role | VARCHAR(50) | Role determining administrative permissions. | NOT NULL |
| 41 | Payment | payment_id | INT | Unique identifier for payment record. | PK; NOT NULL |
| 42 | Payment | order_id | INT | Order associated with payment. | FK → CustomerOrder(order_id); NOT NULL |
| 43 | Payment | amount | DECIMAL(10,2) | Amount submitted for payment. | NOT NULL; amount \>= 0 |
| 44 | Payment | status | VARCHAR(20) | Current payment transaction outcome. | NOT NULL; allowed values TBD |
| 45 | Payment | provider_reference | VARCHAR(255) | Reference returned by provider, if supplied. | NULL allowed |
| 46 | Payment | created_at | DATETIME | Time payment record was created. | NOT NULL |

