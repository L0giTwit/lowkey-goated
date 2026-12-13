import { util } from '@aws-appsync/utils';

export function request(ctx) {
  return {
    payload: {
      groupId: ctx.args.groupId,
      universityId: ctx.args.universityId,
      eventType: ctx.args.eventType,
      payloadJson: ctx.args.payloadJson,
      publishedAt: util.time.nowISO8601(),
    },
  };
}

export function response(ctx) {
  return ctx.result;
}
