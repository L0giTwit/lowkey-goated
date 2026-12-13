import { util } from '@aws-appsync/utils';

export function request(ctx) {
  return {
    payload: {
      universityId: ctx.args.universityId,
      eventType: ctx.args.eventType,
      destinationId: ctx.args.destinationId,
      departureDate: ctx.args.departureDate,
      payloadJson: ctx.args.payloadJson,
      publishedAt: util.time.nowISO8601(),
    },
  };
}

export function response(ctx) {
  return ctx.result;
}
