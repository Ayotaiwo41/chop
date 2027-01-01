import { label } from "@/lib/format";
import { EQUIPMENT, SKILLS, type Skill } from "@/lib/types";

import { Choice, Question, toggled } from "./fields";
import type { StepProps } from "./planner";

const MINUTES = [15, 30, 45, 60, 240];
const SKILL_DETAILS: Record<Skill, string> = {
  beginner: "Simple steps only",
  comfortable: "I cook most weeks",
  confident: "Give me anything",
};

export function KitchenStep({ draft, update }: StepProps) {
  return (
    <>
      <Question title="What can you cook with?" hint="Pick everything you have.">
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {EQUIPMENT.map((item) => (
            <Choice
              key={item}
              type="checkbox"
              checked={draft.equipment.includes(item)}
              onChange={() => update({ equipment: toggled(draft.equipment, item) })}
            >
              {label(item)}
            </Choice>
          ))}
        </div>
      </Question>
      <Question title="What’s the longest you’d cook?">
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
          {MINUTES.map((minutes) => (
            <Choice
              key={minutes}
              name="minutes"
              checked={draft.maxMinutes === minutes}
              onChange={() => update({ maxMinutes: minutes })}
            >
              {minutes === 240 ? "Any time" : `${minutes} min`}
            </Choice>
          ))}
        </div>
      </Question>
      <Question title="How are you in the kitchen?">
        <div className="grid gap-2 sm:grid-cols-3">
          {SKILLS.map((skill) => (
            <Choice
              key={skill}
              name="skill"
              checked={draft.skill === skill}
              onChange={() => update({ skill })}
              detail={SKILL_DETAILS[skill]}
            >
              {label(skill)}
            </Choice>
          ))}
        </div>
      </Question>
    </>
  );
}
