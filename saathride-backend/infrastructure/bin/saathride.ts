#!/usr/bin/env node
import * as cdk from 'aws-cdk-lib';
import { SaathRideStack, SaathRideEnvConfig } from '../lib/saathride-stack';

const app = new cdk.App();

const envName = (app.node.tryGetContext('env') as 'dev' | 'prod') || 'dev';
const region = (app.node.tryGetContext('region') as string) || process.env.CDK_DEFAULT_REGION || 'ap-south-1';
const account = process.env.CDK_DEFAULT_ACCOUNT;

const configs: Record<'dev' | 'prod', SaathRideEnvConfig> = {
  dev: {
    environment: 'dev',
    allowedUniversityDomains: 'university.edu,campus.ac.in,iitbbs.ac.in',
    sesSenderEmail: 'noreply@dev.saathride.example.edu',
    campusTimezone: 'Asia/Kolkata',
    corsAllowOrigins: 'http://localhost:3000,http://localhost:5173',
    locationDataProvider: 'Esri',
    enablePointInTimeRecovery: false,
    logRetentionDays: cdk.aws_logs.RetentionDays.TWO_WEEKS,
    removalPolicy: cdk.RemovalPolicy.DESTROY,
    requireAdminApproval: false,
  },
  prod: {
    environment: 'prod',
    allowedUniversityDomains: process.env.ALLOWED_UNIVERSITY_DOMAINS || 'university.edu,campus.ac.in',
    sesSenderEmail: process.env.SES_SENDER_EMAIL || 'noreply@saathride.example.edu',
    campusTimezone: process.env.CAMPUS_TIMEZONE || 'Asia/Kolkata',
    corsAllowOrigins: process.env.CORS_ALLOW_ORIGINS || 'https://app.saathride.example.edu',
    locationDataProvider: 'Esri',
    enablePointInTimeRecovery: true,
    logRetentionDays: cdk.aws_logs.RetentionDays.THREE_MONTHS,
    removalPolicy: cdk.RemovalPolicy.RETAIN,
    requireAdminApproval: true,
  },
};

const selectedConfig = configs[envName];

new SaathRideStack(app, `SaathRideStack-${selectedConfig.environment}`, {
  env: account ? { account, region } : { region },
  config: selectedConfig,
  description: `SaathRide Shared Ride Coordination Platform (${selectedConfig.environment})`,
});
