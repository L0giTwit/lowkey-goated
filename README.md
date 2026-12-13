# lowkey-goated
Project Title: SaathRide – Smart Campus Mobility & Ride-Sharing Platform

1. Problem

Students travelling along the same routes at similar times, especially during semester breaks, often book separate cabs or other transportation instead of sharing rides. This results in higher individual travel expenses and a lack of coordination among students who could conveniently travel together. There is no centralized platform to connect students based on their routes, departure timings, and travel compatibility.

Additionally, KIIT students often travel between different campuses without knowing the availability, location, and timings of campus e-carts. Due to the lack of a centralized platform providing e-cart schedules and tracking information, students may end up waiting unnecessarily, spending more on alternative transportation, or walking longer distances to reach their destinations.

2. Idea

We propose SaathRide, a smart campus mobility platform that connects students travelling along similar routes and provides real-time information about KIIT e-cart availability.

The platform combines ride-sharing, route and time compatibility matching, and e-cart tracking to make campus transportation more affordable, convenient, and accessible.

3. Who It Helps

- KIIT students travelling between different campuses.
- Hostel students travelling to railway stations and airports during semester breaks.
- Students and staff looking for affordable shared transportation.
- Students who regularly depend on campus e-carts for commuting.

4. Main Features

- Smart Ride Matching: Matches students travelling along similar routes and at similar times so they can share transportation and split travel expenses.
- Route & Time Compatibility: Displays compatibility between students based on their selected destination, departure time, and route.
- KIIT E-Cart Tracking: Provides e-cart location, availability, and schedule information so students can plan their campus commute without unnecessary waiting.
- Verified Campus Accounts: Restricts access exclusively to KIIT students through KIIT ID-based authentication.
- Ratings & Reviews: Allows students to rate e-cart drivers and share feedback about their experience.
- Safety & Reporting: Includes reporting features to report inappropriate behaviour or issues during shared rides.
- Ride Details: Displays available rides, pickup points, destinations, and departure times.

5. AI Tools & AWS Technologies

AI Component:

- Amazon Bedrock – Generative AI service that can power a campus commute assistant to answer student queries about e-cart schedules, campus routes, and transportation options using verified campus information.
- AI-assisted commute recommendations – Can suggest suitable travel options based on student preferences and available commute information.

AWS Cloud Services:

- Amazon Cognito – Secure student authentication and account verification.
- Amazon API Gateway – Connects the frontend application with backend services.
- AWS Lambda – Handles ride matching, compatibility calculations, and application logic.
- Amazon DynamoDB – Stores student profiles, ride details, ratings, reports, and e-cart schedules.
- Amazon Location Service – Supports maps, route planning, and location tracking for e-carts.
- Amazon EventBridge – Can automate schedule-based notifications and updates.

6. Deployment & Implementation

- Frontend Deployment: The SaathRide web application has been successfully deployed using Vercel and is accessible through its live deployment URL.
- AWS Integration: Our initial implementation and development approach involved AWS cloud services.
- Deployment Challenge: During the final stage of the hackathon, our AWS Console access was interrupted because our AWS account was suspended. As a result, we faced limitations in completing the intended AWS deployment and integrations.
- Alternative Deployment: To ensure that our project remained accessible for evaluation, we deployed the web application using Vercel.

7. Login / Access Details

- Login is exclusively available to KIIT students using their KIIT IDs.
- Only users with valid KIIT credentials are permitted to access the platform.

The platform is designed to make campus commuting more affordable, accessible, coordinated, and safer for the KIIT community.
