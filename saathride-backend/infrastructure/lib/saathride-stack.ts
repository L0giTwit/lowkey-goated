import * as fs from 'fs';
import * as path from 'path';
import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import * as apigwv2 from 'aws-cdk-lib/aws-apigatewayv2';
import { HttpLambdaIntegration } from 'aws-cdk-lib/aws-apigatewayv2-integrations';
import { HttpUserPoolAuthorizer } from 'aws-cdk-lib/aws-apigatewayv2-authorizers';
import * as appsync from 'aws-cdk-lib/aws-appsync';
import * as cloudwatch from 'aws-cdk-lib/aws-cloudwatch';
import * as cognito from 'aws-cdk-lib/aws-cognito';
import * as dynamodb from 'aws-cdk-lib/aws-dynamodb';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import { SqsEventSource } from 'aws-cdk-lib/aws-lambda-event-sources';
import * as location from 'aws-cdk-lib/aws-location';
import * as logs from 'aws-cdk-lib/aws-logs';
import * as scheduler from 'aws-cdk-lib/aws-scheduler';
import * as sqs from 'aws-cdk-lib/aws-sqs';
import * as sfn from 'aws-cdk-lib/aws-stepfunctions';

export interface SaathRideEnvConfig {
  environment: 'dev' | 'prod';
  allowedUniversityDomains: string;
  sesSenderEmail: string;
  campusTimezone: string;
  corsAllowOrigins: string;
  locationDataProvider: 'Esri' | 'Here';
  enablePointInTimeRecovery: boolean;
  logRetentionDays: logs.RetentionDays;
  removalPolicy: cdk.RemovalPolicy;
  requireAdminApproval: boolean;
}

export interface SaathRideStackProps extends cdk.StackProps {
  config: SaathRideEnvConfig;
}

export class SaathRideStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props: SaathRideStackProps) {
    super(scope, id, props);

    const { config } = props;
    const envSuffix = config.environment;
    const backendRoot = path.resolve(__dirname, '../..');

    // 1. Amazon DynamoDB Single-Table Architecture
    const table = new dynamodb.Table(this, 'SaathRideTable', {
      tableName: `saathride-${envSuffix}`,
      partitionKey: { name: 'PK', type: dynamodb.AttributeType.STRING },
      sortKey: { name: 'SK', type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecoverySpecification: {
        pointInTimeRecoveryEnabled: config.enablePointInTimeRecovery,
      },
      timeToLiveAttribute: 'ttl',
      removalPolicy: config.removalPolicy,
    });

    table.addGlobalSecondaryIndex({
      indexName: 'GSI1',
      partitionKey: { name: 'GSI1PK', type: dynamodb.AttributeType.STRING },
      sortKey: { name: 'GSI1SK', type: dynamodb.AttributeType.STRING },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    table.addGlobalSecondaryIndex({
      indexName: 'GSI2',
      partitionKey: { name: 'GSI2PK', type: dynamodb.AttributeType.STRING },
      sortKey: { name: 'GSI2SK', type: dynamodb.AttributeType.STRING },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    table.addGlobalSecondaryIndex({
      indexName: 'GSI3',
      partitionKey: { name: 'GSI3PK', type: dynamodb.AttributeType.STRING },
      sortKey: { name: 'GSI3SK', type: dynamodb.AttributeType.STRING },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    // 2. Amazon SQS Queues & Dead-Letter Queues
    const notificationDlq = new sqs.Queue(this, 'NotificationDLQ', {
      queueName: `saathride-notification-dlq-${envSuffix}`,
      retentionPeriod: cdk.Duration.days(14),
      encryption: sqs.QueueEncryption.SQS_MANAGED,
    });

    const notificationQueue = new sqs.Queue(this, 'NotificationQueue', {
      queueName: `saathride-notification-queue-${envSuffix}`,
      visibilityTimeout: cdk.Duration.seconds(60),
      encryption: sqs.QueueEncryption.SQS_MANAGED,
      deadLetterQueue: {
        queue: notificationDlq,
        maxReceiveCount: 3,
      },
    });

    const reportDlq = new sqs.Queue(this, 'ReportDLQ', {
      queueName: `saathride-report-dlq-${envSuffix}`,
      retentionPeriod: cdk.Duration.days(14),
      encryption: sqs.QueueEncryption.SQS_MANAGED,
    });

    const reportQueue = new sqs.Queue(this, 'ReportQueue', {
      queueName: `saathride-report-queue-${envSuffix}`,
      visibilityTimeout: cdk.Duration.seconds(60),
      encryption: sqs.QueueEncryption.SQS_MANAGED,
      deadLetterQueue: {
        queue: reportDlq,
        maxReceiveCount: 3,
      },
    });

    // 3. Amazon Location Service Resources
    const routeCalculator = new location.CfnRouteCalculator(this, 'RouteCalculator', {
      calculatorName: `saathride-route-calculator-${envSuffix}`,
      dataSource: config.locationDataProvider,
      description: 'SaathRide road-route and route-matrix calculator for campus ride matching',
    });

    const placeIndex = new location.CfnPlaceIndex(this, 'PlaceIndex', {
      indexName: `saathride-place-index-${envSuffix}`,
      dataSource: config.locationDataProvider,
      description: 'SaathRide place search index',
    });

    // Lambda Packaging Asset (bundled with dependencies via Docker or prebuilt layer/package)
    const lambdaCode = lambda.Code.fromAsset(backendRoot, {
      exclude: [
        '.venv',
        'infrastructure',
        'tests',
        'docs',
        '.git',
        '.pytest_cache',
        '__pycache__',
      ],
    });

    const commonLambdaEnv = {
      ENVIRONMENT: envSuffix,
      STORAGE_BACKEND: 'dynamodb',
      AUTH_MODE: 'cognito',
      ROUTING_MODE: 'amazon_location',
      INTEGRATIONS_MODE: 'aws',
      DYNAMODB_TABLE_NAME: table.tableName,
      ALLOWED_UNIVERSITY_DOMAINS: config.allowedUniversityDomains,
      REQUIRE_ADMIN_APPROVAL: String(config.requireAdminApproval),
      CAMPUS_TIMEZONE: config.campusTimezone,
      SES_SENDER_EMAIL: config.sesSenderEmail,
      USE_MOCK_AUTH: 'false',
      USE_MOCK_ROUTING: 'false',
      USE_MOCK_AWS_INTEGRATIONS: 'false',
    };

    // 4. Cognito Triggers & User Pool
    const preSignUpFn = new lambda.Function(this, 'CognitoPreSignUpFn', {
      functionName: `saathride-cognito-presignup-${envSuffix}`,
      runtime: lambda.Runtime.PYTHON_3_13,
      handler: 'app.workers.cognito_triggers.pre_sign_up_handler',
      code: lambdaCode,
      timeout: cdk.Duration.seconds(10),
      memorySize: 256,
      environment: commonLambdaEnv,
      logGroup: new logs.LogGroup(this, 'PreSignUpLogGroup', {
        retention: config.logRetentionDays,
        removalPolicy: config.removalPolicy,
      }),
    });

    const postConfirmationFn = new lambda.Function(this, 'CognitoPostConfirmationFn', {
      functionName: `saathride-cognito-postconfirm-${envSuffix}`,
      runtime: lambda.Runtime.PYTHON_3_13,
      handler: 'app.workers.cognito_triggers.post_confirmation_handler',
      code: lambdaCode,
      timeout: cdk.Duration.seconds(15),
      memorySize: 256,
      environment: commonLambdaEnv,
      logGroup: new logs.LogGroup(this, 'PostConfirmationLogGroup', {
        retention: config.logRetentionDays,
        removalPolicy: config.removalPolicy,
      }),
    });
    table.grantReadWriteData(postConfirmationFn);

    const userPool = new cognito.UserPool(this, 'SaathRideUserPool', {
      userPoolName: `saathride-users-${envSuffix}`,
      selfSignUpEnabled: true,
      signInAliases: { email: true },
      autoVerify: { email: true },
      standardAttributes: {
        email: { required: true, mutable: false },
        fullname: { required: true, mutable: true },
      },
      customAttributes: {
        university_id: new cognito.StringAttribute({ mutable: true }),
        role: new cognito.StringAttribute({ mutable: true }),
      },
      passwordPolicy: {
        minLength: 10,
        requireLowercase: true,
        requireUppercase: true,
        requireDigits: true,
        requireSymbols: true,
      },
      lambdaTriggers: {
        preSignUp: preSignUpFn,
        postConfirmation: postConfirmationFn,
      },
      accountRecovery: cognito.AccountRecovery.EMAIL_ONLY,
      removalPolicy: config.removalPolicy,
    });

    const userPoolClient = userPool.addClient('SaathRideAppClient', {
      userPoolClientName: `saathride-client-${envSuffix}`,
      generateSecret: false,
      authFlows: {
        userSrp: true,
        userPassword: true,
      },
      accessTokenValidity: cdk.Duration.hours(2),
      idTokenValidity: cdk.Duration.hours(2),
      refreshTokenValidity: cdk.Duration.days(30),
    });

    new cognito.CfnUserPoolGroup(this, 'StudentGroup', {
      userPoolId: userPool.userPoolId,
      groupName: 'STUDENT',
      description: 'Verified university students',
    });
    new cognito.CfnUserPoolGroup(this, 'StaffGroup', {
      userPoolId: userPool.userPoolId,
      groupName: 'STAFF',
      description: 'Verified university staff and faculty',
    });
    new cognito.CfnUserPoolGroup(this, 'AdminGroup', {
      userPoolId: userPool.userPoolId,
      groupName: 'ADMIN',
      description: 'University administrators',
    });

    // 5. AWS AppSync GraphQL API for Authorised Real-Time Updates
    const appSyncApi = new appsync.GraphqlApi(this, 'SaathRideAppSyncApi', {
      name: `saathride-realtime-${envSuffix}`,
      definition: appsync.Definition.fromFile(path.join(backendRoot, 'graphql/schema.graphql')),
      authorizationConfig: {
        defaultAuthorization: {
          authorizationType: appsync.AuthorizationType.USER_POOL,
          userPoolConfig: {
            userPool,
          },
        },
        additionalAuthorizationModes: [
          {
            authorizationType: appsync.AuthorizationType.IAM,
          },
        ],
      },
      xrayEnabled: true,
      logConfig: {
        fieldLogLevel: appsync.FieldLogLevel.ERROR,
        retention: config.logRetentionDays,
      },
    });

    const noneDs = appSyncApi.addNoneDataSource('NoneDataSource');
    const ddbDs = appSyncApi.addDynamoDbDataSource('DynamoDbMembershipDataSource', table);

    appSyncApi.createResolver('PublishBoardEventResolver', {
      typeName: 'Mutation',
      fieldName: 'publishBoardEvent',
      dataSource: noneDs,
      runtime: appsync.FunctionRuntime.JS_1_0_0,
      code: appsync.Code.fromAsset(path.join(backendRoot, 'graphql/resolvers/publishBoardEvent.js')),
    });

    appSyncApi.createResolver('PublishGroupEventResolver', {
      typeName: 'Mutation',
      fieldName: 'publishGroupEvent',
      dataSource: noneDs,
      runtime: appsync.FunctionRuntime.JS_1_0_0,
      code: appsync.Code.fromAsset(path.join(backendRoot, 'graphql/resolvers/publishGroupEvent.js')),
    });

    appSyncApi.createResolver('OnBoardEventResolver', {
      typeName: 'Subscription',
      fieldName: 'onBoardEvent',
      dataSource: noneDs,
      runtime: appsync.FunctionRuntime.JS_1_0_0,
      code: appsync.Code.fromAsset(path.join(backendRoot, 'graphql/resolvers/onBoardEvent.js')),
    });

    appSyncApi.createResolver('OnGroupEventResolver', {
      typeName: 'Subscription',
      fieldName: 'onGroupEvent',
      dataSource: ddbDs,
      runtime: appsync.FunctionRuntime.JS_1_0_0,
      code: appsync.Code.fromAsset(path.join(backendRoot, 'graphql/resolvers/onGroupEvent.js')),
    });

    // 6. Notification Worker Lambda (SQS -> SES)
    const notificationWorkerFn = new lambda.Function(this, 'NotificationWorkerFn', {
      functionName: `saathride-notification-worker-${envSuffix}`,
      runtime: lambda.Runtime.PYTHON_3_13,
      handler: 'app.workers.notification_worker.lambda_handler',
      code: lambdaCode,
      timeout: cdk.Duration.seconds(30),
      memorySize: 256,
      environment: commonLambdaEnv,
      logGroup: new logs.LogGroup(this, 'NotificationWorkerLogGroup', {
        retention: config.logRetentionDays,
        removalPolicy: config.removalPolicy,
      }),
    });
    table.grantReadWriteData(notificationWorkerFn);
    notificationWorkerFn.addEventSource(
      new SqsEventSource(notificationQueue, {
        batchSize: 10,
        reportBatchItemFailures: true,
      })
    );
    notificationWorkerFn.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ['ses:SendEmail', 'ses:SendRawEmail'],
        resources: ['*'],
        conditions: {
          StringEquals: { 'ses:FromAddress': config.sesSenderEmail },
        },
      })
    );

    // 7. EventBridge Scheduler Group & IAM Execution Role
    const schedulerGroupName = `saathride-reminders-${envSuffix}`;
    new scheduler.CfnScheduleGroup(this, 'DepartureReminderScheduleGroup', {
      name: schedulerGroupName,
    });

    const schedulerExecutionRole = new iam.Role(this, 'EventBridgeSchedulerRole', {
      assumedBy: new iam.ServicePrincipal('scheduler.amazonaws.com'),
      description: 'Allows EventBridge Scheduler to enqueue departure reminders on SQS',
    });
    notificationQueue.grantSendMessages(schedulerExecutionRole);

    // 8. Report Workflow Worker Lambda & Step Functions State Machine
    const reportWorkflowWorkerFn = new lambda.Function(this, 'ReportWorkflowWorkerFn', {
      functionName: `saathride-report-workflow-worker-${envSuffix}`,
      runtime: lambda.Runtime.PYTHON_3_13,
      handler: 'app.workers.report_workflow_worker.lambda_handler',
      code: lambdaCode,
      timeout: cdk.Duration.seconds(30),
      memorySize: 256,
      environment: commonLambdaEnv,
      logGroup: new logs.LogGroup(this, 'ReportWorkflowWorkerLogGroup', {
        retention: config.logRetentionDays,
        removalPolicy: config.removalPolicy,
      }),
    });
    table.grantReadWriteData(reportWorkflowWorkerFn);
    reportWorkflowWorkerFn.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ['ses:SendEmail'],
        resources: ['*'],
      })
    );

    const aslTemplate = fs.readFileSync(
      path.join(backendRoot, 'state-machines/report_workflow.asl.json'),
      'utf-8'
    );
    const aslDefinition = aslTemplate.replace(
      /\$\{ReportWorkflowLambdaArn\}/g,
      reportWorkflowWorkerFn.functionArn
    );

    const sfnLogGroup = new logs.LogGroup(this, 'ReportStateMachineLogGroup', {
      retention: config.logRetentionDays,
      removalPolicy: config.removalPolicy,
    });

    const reportStateMachine = new sfn.StateMachine(this, 'ReportWorkflowStateMachine', {
      stateMachineName: `saathride-report-workflow-${envSuffix}`,
      definitionBody: sfn.DefinitionBody.fromString(aslDefinition),
      timeout: cdk.Duration.days(31),
      logs: {
        destination: sfnLogGroup,
        level: sfn.LogLevel.ERROR,
      },
    });
    reportWorkflowWorkerFn.grantInvoke(reportStateMachine);

    // 9. FastAPI + Mangum Core API Lambda
    const apiLambda = new lambda.Function(this, 'SaathRideApiFn', {
      functionName: `saathride-api-${envSuffix}`,
      runtime: lambda.Runtime.PYTHON_3_13,
      handler: 'app.main.handler',
      code: lambdaCode,
      timeout: cdk.Duration.seconds(30),
      memorySize: 512,
      environment: {
        ...commonLambdaEnv,
        CORS_ALLOW_ORIGINS: config.corsAllowOrigins,
        COGNITO_USER_POOL_ID: userPool.userPoolId,
        COGNITO_APP_CLIENT_ID: userPoolClient.userPoolClientId,
        LOCATION_ROUTE_CALCULATOR: routeCalculator.calculatorName,
        LOCATION_PLACE_INDEX: placeIndex.indexName,
        EVENTBRIDGE_SCHEDULER_GROUP: schedulerGroupName,
        EVENTBRIDGE_SCHEDULER_ROLE_ARN: schedulerExecutionRole.roleArn,
        NOTIFICATION_QUEUE_URL: notificationQueue.queueUrl,
        REPORT_QUEUE_URL: reportQueue.queueUrl,
        NOTIFICATION_LAMBDA_ARN: notificationWorkerFn.functionArn,
        REPORT_STATE_MACHINE_ARN: reportStateMachine.stateMachineArn,
        APPSYNC_GRAPHQL_ENDPOINT: appSyncApi.graphqlUrl,
        APPSYNC_API_ID: appSyncApi.apiId,
      },
      logGroup: new logs.LogGroup(this, 'ApiLambdaLogGroup', {
        retention: config.logRetentionDays,
        removalPolicy: config.removalPolicy,
      }),
    });

    table.grantReadWriteData(apiLambda);
    notificationQueue.grantSendMessages(apiLambda);
    reportQueue.grantSendMessages(apiLambda);
    reportStateMachine.grantStartExecution(apiLambda);
    reportStateMachine.grantTaskResponse(apiLambda);
    appSyncApi.grantMutation(apiLambda, 'publishBoardEvent', 'publishGroupEvent');

    apiLambda.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ['geo:CalculateRoute', 'geo:CalculateRouteMatrix'],
        resources: [routeCalculator.attrArn],
      })
    );
    apiLambda.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ['geo:SearchPlaceIndexForText', 'geo:SearchPlaceIndexForPosition'],
        resources: [placeIndex.attrArn],
      })
    );
    apiLambda.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          'scheduler:CreateSchedule',
          'scheduler:UpdateSchedule',
          'scheduler:DeleteSchedule',
          'scheduler:GetSchedule',
        ],
        resources: [
          `arn:aws:scheduler:${this.region}:${this.account}:schedule/${schedulerGroupName}/*`,
        ],
      })
    );
    apiLambda.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ['iam:PassRole'],
        resources: [schedulerExecutionRole.roleArn],
      })
    );
    apiLambda.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ['cognito-idp:AdminEnableUser', 'cognito-idp:AdminDisableUser'],
        resources: [userPool.userPoolArn],
      })
    );

    // 10. Amazon API Gateway HTTP API + Cognito JWT Authorizer
    const httpApi = new apigwv2.HttpApi(this, 'SaathRideHttpApi', {
      apiName: `saathride-http-api-${envSuffix}`,
      corsPreflight: {
        allowOrigins: config.corsAllowOrigins.split(',').map((s) => s.trim()),
        allowMethods: [
          apigwv2.CorsHttpMethod.GET,
          apigwv2.CorsHttpMethod.POST,
          apigwv2.CorsHttpMethod.PATCH,
          apigwv2.CorsHttpMethod.DELETE,
          apigwv2.CorsHttpMethod.OPTIONS,
        ],
        allowHeaders: ['Authorization', 'Content-Type', 'Idempotency-Key', 'X-Request-Id'],
      },
    });

    const jwtAuthorizer = new HttpUserPoolAuthorizer('CognitoJwtAuthorizer', userPool, {
      userPoolClients: [userPoolClient],
    });

    const apiIntegration = new HttpLambdaIntegration('FastApiIntegration', apiLambda);

    httpApi.addRoutes({
      path: '/health',
      methods: [apigwv2.HttpMethod.GET],
      integration: apiIntegration,
    });
    httpApi.addRoutes({
      path: '/docs',
      methods: [apigwv2.HttpMethod.GET],
      integration: apiIntegration,
    });
    httpApi.addRoutes({
      path: '/openapi.json',
      methods: [apigwv2.HttpMethod.GET],
      integration: apiIntegration,
    });
    httpApi.addRoutes({
      path: '/api/v1/{proxy+}',
      methods: [apigwv2.HttpMethod.ANY],
      integration: apiIntegration,
      authorizer: jwtAuthorizer,
    });

    // 11. CloudWatch Alarms for API Errors & SQS Dead-Letter Queues
    new cloudwatch.Alarm(this, 'ApiLambdaErrorsAlarm', {
      alarmName: `saathride-api-errors-${envSuffix}`,
      metric: apiLambda.metricErrors({ period: cdk.Duration.minutes(5) }),
      threshold: 5,
      evaluationPeriods: 1,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
    });

    new cloudwatch.Alarm(this, 'NotificationDlqAlarm', {
      alarmName: `saathride-notification-dlq-${envSuffix}`,
      metric: notificationDlq.metricApproximateNumberOfMessagesVisible({
        period: cdk.Duration.minutes(5),
      }),
      threshold: 1,
      evaluationPeriods: 1,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
    });

    new cloudwatch.Alarm(this, 'ReportDlqAlarm', {
      alarmName: `saathride-report-dlq-${envSuffix}`,
      metric: reportDlq.metricApproximateNumberOfMessagesVisible({
        period: cdk.Duration.minutes(5),
      }),
      threshold: 1,
      evaluationPeriods: 1,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
    });

    // 12. Deployment Outputs
    new cdk.CfnOutput(this, 'ApiEndpoint', {
      value: httpApi.apiEndpoint,
      description: 'API Gateway HTTP API base URL',
    });
    new cdk.CfnOutput(this, 'CognitoUserPoolId', {
      value: userPool.userPoolId,
    });
    new cdk.CfnOutput(this, 'CognitoAppClientId', {
      value: userPoolClient.userPoolClientId,
    });
    new cdk.CfnOutput(this, 'AppSyncGraphQLEndpoint', {
      value: appSyncApi.graphqlUrl,
    });
    new cdk.CfnOutput(this, 'AppSyncApiId', {
      value: appSyncApi.apiId,
    });
    new cdk.CfnOutput(this, 'DynamoDBTableName', {
      value: table.tableName,
    });
    new cdk.CfnOutput(this, 'NotificationQueueUrl', {
      value: notificationQueue.queueUrl,
    });
    new cdk.CfnOutput(this, 'ReportStateMachineArn', {
      value: reportStateMachine.stateMachineArn,
    });
    new cdk.CfnOutput(this, 'LocationRouteCalculatorName', {
      value: routeCalculator.calculatorName,
    });
    new cdk.CfnOutput(this, 'LocationPlaceIndexName', {
      value: placeIndex.indexName,
    });
  }
}
