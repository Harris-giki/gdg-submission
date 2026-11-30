import { NextResponse } from "next/server";
import { hashPassword, protectIrisPassword } from "@/lib/crypto";
import { dbErrorMessage, getUsersCollection } from "@/lib/mongodb";

export async function POST(req: Request) {
  try {
    const {
      name,
      email,
      cnic,
      phone,
      password,
      irisPortalEmail,
      irisPortalPassword,
    } = await req.json();

    // Validate required fields
    if (!name || !email || !cnic || !phone || !password) {
      return NextResponse.json(
        { error: "All fields are required" },
        { status: 400 },
      );
    }

    // Validate email format
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(email)) {
      return NextResponse.json(
        { error: "Invalid email format" },
        { status: 400 },
      );
    }

    // Validate CNIC format (13 digits)
    const cnicRegex = /^\d{13}$/;
    if (!cnicRegex.test(cnic.replace(/-/g, ""))) {
      return NextResponse.json(
        { error: "CNIC must be 13 digits" },
        { status: 400 },
      );
    }

    // Validate phone format
    const phoneRegex = /^[\d\s\-\+\(\)]+$/;
    if (!phoneRegex.test(phone) || phone.replace(/\D/g, "").length < 10) {
      return NextResponse.json(
        { error: "Invalid phone number format" },
        { status: 400 },
      );
    }

    const users = await getUsersCollection();

    // Check email and CNIC in one query
    const normalizedEmail = email.toLowerCase().trim();
    const normalizedCnic = cnic.replace(/-/g, "");
    const existing = await users.findOne(
      { $or: [{ email: normalizedEmail }, { cnic: normalizedCnic }] },
      { projection: { email: 1 } },
    );

    if (existing) {
      return NextResponse.json(
        {
          error:
            existing.email === normalizedEmail
              ? "User with this email already exists"
              : "User with this CNIC already exists",
        },
        { status: 409 },
      );
    }

    let irisPass: string;
    try {
      irisPass = protectIrisPassword(irisPortalPassword || password);
    } catch (error) {
      console.error("Signup configuration error:", error);
      return NextResponse.json(
        { error: "Server configuration error" },
        { status: 500 },
      );
    }

    // Create new user document
    const userData = {
      name: name.trim(),
      email: normalizedEmail,
      cnic: normalizedCnic, // Store CNIC without dashes
      phone: phone.trim(),
      // One-way scrypt hash; the plaintext login password is never stored
      password: await hashPassword(password),
      // Lowercased: the backend looks users up by lowercased iris_email
      iris_email: irisPortalEmail?.trim().toLowerCase() || normalizedEmail,
      // AES-256-GCM encrypted; the automation server decrypts it to log in to IRIS
      iris_pass: irisPass,
      createdAt: new Date(),
      updatedAt: new Date(),
    };

    // Insert user into database
    const result = await users.insertOne(userData);

    if (!result.insertedId) {
      return NextResponse.json(
        { error: "Failed to create user account" },
        { status: 500 },
      );
    }

    return NextResponse.json({
      success: true,
      message: "Signup successful",
      user: {
        name: userData.name,
        email: userData.email,
        cnic: userData.cnic,
        phone: userData.phone,
      },
    });
  } catch (error: unknown) {
    console.error("Signup error:", error);
    // Unique index on email/CNIC rejects a concurrent duplicate signup
    if ((error as { code?: number }).code === 11000) {
      return NextResponse.json(
        { error: "User with this email or CNIC already exists" },
        { status: 409 },
      );
    }
    return NextResponse.json(
      { error: dbErrorMessage(error, "An error occurred during signup") },
      { status: 500 },
    );
  }
}
