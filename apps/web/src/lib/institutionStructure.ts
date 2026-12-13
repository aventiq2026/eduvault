export interface StructureConfig {
  division_singular: string;
  division_plural: string;
  subdivision_singular: string;
  subdivision_plural: string;
  programme_singular: string;
  programme_plural: string;
  level_singular: string;
  level_plural: string;
  level_options: string[];
  course_singular: string;
  course_plural: string;
  student_id_label: string;
  period_type: 'semester' | 'term' | string;
  default_periods: string[];
  use_faculties: boolean;
  use_departments: boolean;
  use_programmes: boolean;
  use_credit_units: boolean;
  use_class_positions: boolean;
}

export const CATEGORY_STRUCTURE_DEFAULTS: Record<string, StructureConfig> = {
  University: {
    division_singular: 'Faculty / School',
    division_plural: 'Faculties & Schools',
    subdivision_singular: 'Department',
    subdivision_plural: 'Departments',
    programme_singular: 'Degree Programme',
    programme_plural: 'Degree Programmes',
    level_singular: 'Level',
    level_plural: 'Levels',
    level_options: ['100', '200', '300', '400', '500', '600', 'Postgraduate'],
    course_singular: 'Course',
    course_plural: 'Courses',
    student_id_label: 'Matriculation / Student ID',
    period_type: 'semester',
    default_periods: ['First Semester', 'Second Semester'],
    use_faculties: true,
    use_departments: true,
    use_programmes: true,
    use_credit_units: true,
    use_class_positions: false,
  },
  Polytechnic: {
    division_singular: 'School',
    division_plural: 'Schools',
    subdivision_singular: 'Department',
    subdivision_plural: 'Departments',
    programme_singular: 'Diploma Programme',
    programme_plural: 'Diploma Programmes',
    level_singular: 'Level',
    level_plural: 'Levels',
    level_options: ['ND I', 'ND II', 'HND I', 'HND II'],
    course_singular: 'Course',
    course_plural: 'Courses',
    student_id_label: 'Matriculation Number',
    period_type: 'semester',
    default_periods: ['First Semester', 'Second Semester'],
    use_faculties: true,
    use_departments: true,
    use_programmes: true,
    use_credit_units: true,
    use_class_positions: false,
  },
  College: {
    division_singular: 'School / Division',
    division_plural: 'Schools & Divisions',
    subdivision_singular: 'Department',
    subdivision_plural: 'Departments',
    programme_singular: 'Programme / Major',
    programme_plural: 'Programmes & Majors',
    level_singular: 'Year / Level',
    level_plural: 'Years & Levels',
    level_options: ['Year 1', 'Year 2', 'Year 3', 'Year 4'],
    course_singular: 'Course',
    course_plural: 'Courses',
    student_id_label: 'Student ID',
    period_type: 'semester',
    default_periods: ['First Semester', 'Second Semester'],
    use_faculties: true,
    use_departments: true,
    use_programmes: true,
    use_credit_units: true,
    use_class_positions: false,
  },
  'Secondary School': {
    division_singular: 'School Section',
    division_plural: 'School Sections',
    subdivision_singular: 'Stream / Arm',
    subdivision_plural: 'Streams & Arms',
    programme_singular: 'Curriculum Track',
    programme_plural: 'Curriculum Tracks',
    level_singular: 'Class',
    level_plural: 'Classes',
    level_options: ['JSS 1', 'JSS 2', 'JSS 3', 'SS 1', 'SS 2', 'SS 3'],
    course_singular: 'Subject',
    course_plural: 'Subjects',
    student_id_label: 'Admission Number',
    period_type: 'term',
    default_periods: ['First Term', 'Second Term', 'Third Term'],
    use_faculties: true,
    use_departments: true,
    use_programmes: false,
    use_credit_units: false,
    use_class_positions: true,
  },
  'Technical and Vocational Institution': {
    division_singular: 'Trade School / Sector',
    division_plural: 'Trade Schools & Sectors',
    subdivision_singular: 'Trade Department',
    subdivision_plural: 'Trade Departments',
    programme_singular: 'Vocational Track',
    programme_plural: 'Vocational Tracks',
    level_singular: 'Stage',
    level_plural: 'Stages',
    level_options: ['Level 1', 'Level 2', 'Level 3', 'Advanced'],
    course_singular: 'Competency Module',
    course_plural: 'Competency Modules',
    student_id_label: 'Trainee ID',
    period_type: 'term',
    default_periods: ['Term 1', 'Term 2', 'Term 3'],
    use_faculties: true,
    use_departments: true,
    use_programmes: true,
    use_credit_units: true,
    use_class_positions: false,
  },
  'Professional Training Institution': {
    division_singular: 'Academy / Directorate',
    division_plural: 'Academies & Directorates',
    subdivision_singular: 'Practice Area',
    subdivision_plural: 'Practice Areas',
    programme_singular: 'Certification Programme',
    programme_plural: 'Certification Programmes',
    level_singular: 'Diet / Stage',
    level_plural: 'Diets & Stages',
    level_options: ['Foundation', 'Skills / Intermediate', 'Professional', 'Fellowship'],
    course_singular: 'Paper / Module',
    course_plural: 'Papers & Modules',
    student_id_label: 'Candidate Number',
    period_type: 'term',
    default_periods: ['Diet 1', 'Diet 2'],
    use_faculties: true,
    use_departments: true,
    use_programmes: true,
    use_credit_units: false,
    use_class_positions: false,
  },
  Other: {
    division_singular: 'Division / School',
    division_plural: 'Divisions & Schools',
    subdivision_singular: 'Department / Unit',
    subdivision_plural: 'Departments & Units',
    programme_singular: 'Programme',
    programme_plural: 'Programmes',
    level_singular: 'Level / Group',
    level_plural: 'Levels & Groups',
    level_options: ['Level 1', 'Level 2', 'Level 3', 'Level 4'],
    course_singular: 'Course / Subject',
    course_plural: 'Courses & Subjects',
    student_id_label: 'Student ID',
    period_type: 'semester',
    default_periods: ['First Period', 'Second Period'],
    use_faculties: true,
    use_departments: true,
    use_programmes: true,
    use_credit_units: true,
    use_class_positions: false,
  },
};

export function getInstitutionStructure(inst?: any): StructureConfig {
  const cat = inst?.category || 'University';
  const base = CATEGORY_STRUCTURE_DEFAULTS[cat] || CATEGORY_STRUCTURE_DEFAULTS.Other;
  if (inst?.structure_config && typeof inst.structure_config === 'object') {
    return { ...base, ...inst.structure_config };
  }
  return base;
}

export function formatHierarchyChain(struct: StructureConfig): string[] {
  const chain: string[] = [];
  if (struct.use_faculties) chain.push(struct.division_plural);
  if (struct.use_departments) chain.push(struct.subdivision_plural);
  if (struct.use_programmes) chain.push(struct.programme_plural);
  chain.push(struct.level_plural);
  chain.push('Individual Student Records');
  return chain;
}
